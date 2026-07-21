from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attendance_record import AttendanceRecord
from app.models.department import Department
from app.models.employee import Employee
from app.models.shift import Shift

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


async def get_dashboard_summary(db: AsyncSession) -> dict:
    today = datetime.now(VN_TZ).date()
    isoweekday = today.isoweekday()

    total_employees = (
        await db.execute(select(func.count()).select_from(Employee).where(Employee.is_active == True))  # noqa: E712
    ).scalar_one()

    records = (
        await db.execute(select(AttendanceRecord).where(AttendanceRecord.date == today))
    ).scalars().all()

    on_time = sum(1 for r in records if r.type != "remote" and r.status == "on_time")
    late = sum(1 for r in records if r.type != "remote" and r.status == "late")
    remote = sum(1 for r in records if r.type == "remote")

    employees_with_shift = (
        await db.execute(
            select(Employee).where(Employee.is_active == True, Employee.shift_id.is_not(None))  # noqa: E712
        )
    ).scalars().all()
    shift_ids = {e.shift_id for e in employees_with_shift}
    shifts = (await db.execute(select(Shift).where(Shift.id.in_(shift_ids)))).scalars().all() if shift_ids else []
    shift_by_id = {s.id: s for s in shifts}

    record_emp_ids = {r.employee_id for r in records}
    absent = sum(
        1
        for e in employees_with_shift
        if e.shift_id in shift_by_id
        and isoweekday in shift_by_id[e.shift_id].working_days
        and e.id not in record_emp_ids
    )

    dept_ids = {e.department_id for e in employees_with_shift if e.department_id is not None}
    departments = (await db.execute(select(Department).where(Department.id.in_(dept_ids)))).scalars().all() if dept_ids else []
    dept_by_id = {d.id: d for d in departments}
    emp_by_id = {e.id: e for e in employees_with_shift}

    recent_checkins_result = (
        await db.execute(
            select(AttendanceRecord)
            .where(AttendanceRecord.date == today, AttendanceRecord.check_in_time.is_not(None))
            .order_by(AttendanceRecord.check_in_time.desc())
            .limit(10)
        )
    ).scalars().all()
    recent_checkins = []
    for rec in recent_checkins_result:
        emp = emp_by_id.get(rec.employee_id)
        if emp is None:
            continue
        dept = dept_by_id.get(emp.department_id) if emp.department_id else None
        recent_checkins.append(
            {
                "employee_id": str(emp.id),
                "full_name": emp.full_name,
                "department": dept.name if dept else None,
                "check_in_time": rec.check_in_time.isoformat(),
                "status": rec.status,
                "type": rec.type,
            }
        )

    shifts_today = []
    for shift in shifts:
        if isoweekday in shift.working_days:
            count = sum(1 for e in employees_with_shift if e.shift_id == shift.id)
            shifts_today.append(
                {
                    "name": shift.name,
                    "start": shift.start_time.strftime("%H:%M"),
                    "end": shift.end_time.strftime("%H:%M"),
                    "count": count,
                }
            )

    by_department_counts: dict[str, int] = {}
    for e in employees_with_shift:
        dept = dept_by_id.get(e.department_id) if e.department_id else None
        if dept is not None:
            by_department_counts[dept.name] = by_department_counts.get(dept.name, 0) + 1
    by_department = [{"department": name, "count": count} for name, count in by_department_counts.items()]

    return {
        "date": today.isoformat(),
        "stats": {
            "total_employees": total_employees,
            "on_time": on_time,
            "late": late,
            "remote": remote,
            "absent": absent,
        },
        "recent_checkins": recent_checkins,
        "shifts_today": shifts_today,
        "by_department": by_department,
    }
