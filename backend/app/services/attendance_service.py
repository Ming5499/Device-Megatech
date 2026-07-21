from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attendance_record import AttendanceRecord
from app.models.department import Department
from app.models.employee import Employee
from app.models.shift import Shift

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def calculate_status(
    check_in_time: datetime | None, check_out_time: datetime | None, record_date: date, shift: Shift
) -> str:
    if check_in_time is None:
        return "absent"
    if check_out_time is None:
        return "incomplete"

    shift_start_local = datetime.combine(record_date, shift.start_time, tzinfo=VN_TZ)
    deadline = shift_start_local + timedelta(minutes=shift.tolerance_minutes)

    return "on_time" if check_in_time <= deadline else "late"


def resolve_emp_scope(role: str, current_emp_id: str, requested_emp_id: str | None = None) -> str | None:
    if role in ("EMPLOYEE", "GUARD"):
        return current_emp_id
    return requested_emp_id


async def _attendance_rows_for_date(
    db: AsyncSession,
    query_date: date,
    dept_id: str | None = None,
    shift_id: str | None = None,
    emp_id: str | None = None,
) -> list[dict]:
    emp_stmt = select(Employee).where(Employee.is_active == True, Employee.shift_id.is_not(None))  # noqa: E712
    if dept_id is not None:
        emp_stmt = emp_stmt.where(Employee.department_id == dept_id)
    if shift_id is not None:
        emp_stmt = emp_stmt.where(Employee.shift_id == shift_id)
    if emp_id is not None:
        emp_stmt = emp_stmt.where(Employee.id == emp_id)
    employees = (await db.execute(emp_stmt)).scalars().all()
    if not employees:
        return []

    shift_ids = {e.shift_id for e in employees}
    shifts = (await db.execute(select(Shift).where(Shift.id.in_(shift_ids)))).scalars().all()
    shift_by_id = {s.id: s for s in shifts}

    dept_ids = {e.department_id for e in employees if e.department_id is not None}
    departments = (
        (await db.execute(select(Department).where(Department.id.in_(dept_ids)))).scalars().all() if dept_ids else []
    )
    dept_by_id = {d.id: d for d in departments}

    emp_ids = [e.id for e in employees]
    records = (
        await db.execute(
            select(AttendanceRecord).where(
                AttendanceRecord.employee_id.in_(emp_ids), AttendanceRecord.date == query_date
            )
        )
    ).scalars().all()
    record_by_emp = {r.employee_id: r for r in records}

    isoweekday = query_date.isoweekday()
    rows = []
    for emp in employees:
        shift = shift_by_id.get(emp.shift_id)
        if shift is None or isoweekday not in shift.working_days:
            continue
        record = record_by_emp.get(emp.id)
        dept = dept_by_id.get(emp.department_id) if emp.department_id else None
        employee_ref = {"id": str(emp.id), "full_name": emp.full_name, "department": dept.name if dept else None}
        shift_ref = {"name": shift.name, "start_time": shift.start_time.strftime("%H:%M")}
        if record is not None:
            rows.append(
                {
                    "id": str(record.id),
                    "employee": employee_ref,
                    "shift": shift_ref,
                    "date": query_date.isoformat(),
                    "check_in_time": record.check_in_time.isoformat() if record.check_in_time else None,
                    "check_out_time": record.check_out_time.isoformat() if record.check_out_time else None,
                    "status": record.status,
                    "type": record.type,
                }
            )
        else:
            rows.append(
                {
                    "id": None,
                    "employee": employee_ref,
                    "shift": shift_ref,
                    "date": query_date.isoformat(),
                    "check_in_time": None,
                    "check_out_time": None,
                    "status": "absent",
                    "type": None,
                }
            )
    return rows


async def list_daily_attendance(
    db: AsyncSession,
    query_date: date,
    dept_id: str | None,
    shift_id: str | None,
    status: str | None,
    emp_id: str | None,
    page: int,
    per_page: int,
) -> tuple[list[dict], int]:
    rows = await _attendance_rows_for_date(db, query_date, dept_id=dept_id, shift_id=shift_id, emp_id=emp_id)
    if status is not None:
        rows = [r for r in rows if r["status"] == status]
    total = len(rows)
    start = (page - 1) * per_page
    return rows[start : start + per_page], total
