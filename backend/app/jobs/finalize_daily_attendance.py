import uuid
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.db.sync_session import SyncSessionLocal
from app.models.attendance_record import AttendanceRecord
from app.models.employee import Employee
from app.models.shift import Shift

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def finalize_daily_attendance(session_factory=None, today: date | None = None) -> None:
    session_factory = session_factory or SyncSessionLocal
    today = today or datetime.now(VN_TZ).date()
    isoweekday = today.isoweekday()

    with session_factory() as db:
        employees = db.execute(
            select(Employee).where(Employee.is_active == True, Employee.shift_id.is_not(None))  # noqa: E712
        ).scalars().all()
        if not employees:
            return

        shift_ids = {e.shift_id for e in employees}
        shifts = db.execute(select(Shift).where(Shift.id.in_(shift_ids))).scalars().all()
        shift_by_id = {s.id: s for s in shifts}

        existing_emp_ids = set(
            db.execute(
                select(AttendanceRecord.employee_id).where(AttendanceRecord.date == today)
            ).scalars().all()
        )

        now = datetime.now(timezone.utc)
        for emp in employees:
            shift = shift_by_id.get(emp.shift_id)
            if shift is None or isoweekday not in shift.working_days:
                continue
            if emp.id in existing_emp_ids:
                continue  # a record exists — incomplete stays incomplete via calculate_status, nothing to update
            db.add(
                AttendanceRecord(
                    id=uuid.uuid4(), employee_id=emp.id, shift_id=shift.id, date=today,
                    status="absent", type="onsite", created_at=now, updated_at=now,
                )
            )
        db.commit()
