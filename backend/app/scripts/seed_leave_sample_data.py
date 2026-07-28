"""Seed sample Time Off data (leave types, holidays, allocations, requests)
on top of the employees created by seed_sample_data.py, so the Nghi phep
module has something to look at in the local dev UI.

Holiday dates are approximate placeholders for testing the yearly overview
and allocation panels -- not verified official government dates.

Local/dev only -- not for production.

Run: cd backend && .venv312/Scripts/python.exe -m app.scripts.seed_leave_sample_data
"""
import asyncio
import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select

from app.db.base import async_session_factory
from app.models.employee import Employee
from app.models.holiday import Holiday
from app.models.leave_allocation import LeaveAllocation
from app.models.leave_request import LeaveRequest
from app.models.leave_type import LeaveType

LEAVE_TYPES = [
    {"name": "Nghỉ phép năm", "color": "#2E6FF2", "requires_allocation": True},
    {"name": "Nghỉ ốm", "color": "#EB5757", "requires_allocation": False},
    {"name": "Nghỉ không lương", "color": "#828282", "requires_allocation": False},
    {"name": "Nghỉ thai sản", "color": "#BB6BD9", "requires_allocation": False},
]

HOLIDAYS_2026 = [
    {"name": "Tết Dương lịch", "date_from": date(2026, 1, 1), "date_to": date(2026, 1, 1)},
    {"name": "Tết Nguyên Đán", "date_from": date(2026, 2, 14), "date_to": date(2026, 2, 20)},
    {"name": "Giỗ Tổ Hùng Vương", "date_from": date(2026, 4, 26), "date_to": date(2026, 4, 26)},
    {"name": "Giải phóng miền Nam & Quốc tế Lao động", "date_from": date(2026, 4, 30), "date_to": date(2026, 5, 1)},
    {"name": "Quốc khánh", "date_from": date(2026, 9, 2), "date_to": date(2026, 9, 2)},
]

ANNUAL_ALLOCATION_DAYS = 12

# email -> (leave type name, date_from, date_to, half_day, reason, status, reviewed_by email or None)
LEAVE_REQUESTS = [
    ("cuong@fuwa.com.vn", "Nghỉ phép năm", date(2026, 3, 10), date(2026, 3, 12), None,
     "Về quê giỗ ông", "approved", "huong@fuwa.com.vn"),
    ("phuong@fuwa.com.vn", "Nghỉ ốm", date(2026, 7, 30), date(2026, 7, 30), None,
     "Cảm cúm", "pending", None),
    ("kim@fuwa.com.vn", "Nghỉ không lương", date(2026, 6, 1), date(2026, 6, 5), None,
     "Việc gia đình", "rejected", "nguyen@fuwa.com.vn"),
    ("giang@fuwa.com.vn", "Nghỉ phép năm", date(2026, 8, 3), date(2026, 8, 4), None,
     "Du lịch cùng gia đình", "pending", None),
    ("dung@fuwa.com.vn", "Nghỉ thai sản", date(2026, 9, 1), date(2026, 11, 30), None,
     "Nghỉ thai sản theo chế độ", "approved", "huong@fuwa.com.vn"),
    ("kim@fuwa.com.vn", "Nghỉ phép năm", date(2026, 7, 27), date(2026, 7, 29), None,
     "Nghỉ phép cá nhân", "approved", "nguyen@fuwa.com.vn"),
]


def days_count_for(date_from: date, date_to: date, half_day: str | None) -> float:
    if half_day is not None:
        return 0.5
    return (date_to - date_from).days + 1


async def main() -> None:
    async with async_session_factory() as db:
        existing = (await db.execute(
            select(LeaveType).where(LeaveType.name == "Nghỉ phép năm", LeaveType.is_active.is_(True))
        )).scalar_one_or_none()
        if existing is not None:
            print("Leave sample data already present (found an active 'Nghỉ phép năm' leave type) -- "
                  "aborting, nothing changed.")
            return

        employees = (await db.execute(select(Employee))).scalars().all()
        emp_by_email = {e.email: e for e in employees}

        missing = [email for email, *_ in LEAVE_REQUESTS if email not in emp_by_email]
        missing += [email for email in ("huong@fuwa.com.vn", "nguyen@fuwa.com.vn") if email not in emp_by_email]
        if missing:
            print(f"Missing expected employees, aborting: {sorted(set(missing))}")
            return

        now = datetime.now(timezone.utc)
        director = emp_by_email["nguyen@fuwa.com.vn"]

        type_by_name = {}
        for lt in LEAVE_TYPES:
            leave_type = LeaveType(
                id=uuid.uuid4(), name=lt["name"], color=lt["color"],
                requires_allocation=lt["requires_allocation"], is_active=True, created_at=now,
            )
            db.add(leave_type)
            type_by_name[lt["name"]] = leave_type

        for h in HOLIDAYS_2026:
            db.add(Holiday(
                id=uuid.uuid4(), name=h["name"], date_from=h["date_from"], date_to=h["date_to"],
                is_active=True, created_at=now,
            ))

        await db.flush()

        annual_type = type_by_name["Nghỉ phép năm"]
        for emp in employees:
            if emp.email not in {"cuong@fuwa.com.vn", "kim@fuwa.com.vn", "phuong@fuwa.com.vn",
                                  "giang@fuwa.com.vn", "dung@fuwa.com.vn", "huong@fuwa.com.vn",
                                  "nguyen@fuwa.com.vn"}:
                continue
            db.add(LeaveAllocation(
                id=uuid.uuid4(), employee_id=emp.id, leave_type_id=annual_type.id,
                days_granted=ANNUAL_ALLOCATION_DAYS, valid_from=date(2026, 1, 1), valid_to=date(2026, 12, 31),
                note="Cấp phép năm 2026", created_by=director.id, created_at=now,
            ))

        for email, type_name, date_from, date_to, half_day, reason, status, reviewer_email in LEAVE_REQUESTS:
            emp = emp_by_email[email]
            reviewed_by = emp_by_email[reviewer_email].id if reviewer_email else None
            reviewed_at = now - timedelta(days=1) if reviewer_email else None
            db.add(LeaveRequest(
                id=uuid.uuid4(), employee_id=emp.id, leave_type_id=type_by_name[type_name].id,
                date_from=date_from, date_to=date_to, half_day=half_day,
                days_count=days_count_for(date_from, date_to, half_day), reason=reason, status=status,
                reviewed_by=reviewed_by, reviewed_at=reviewed_at, created_by=emp.id, created_at=now,
            ))

        await db.commit()
        print(f"Seeded: {len(LEAVE_TYPES)} leave types, {len(HOLIDAYS_2026)} holidays, "
              f"7 leave allocations (2026, {ANNUAL_ALLOCATION_DAYS} days each), "
              f"{len(LEAVE_REQUESTS)} leave requests.")


if __name__ == "__main__":
    asyncio.run(main())
