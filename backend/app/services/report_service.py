import calendar
import json
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.core.redis_client import get_redis
from app.models.attendance_record import AttendanceRecord
from app.models.department import Department
from app.models.employee import Employee
from app.models.shift import Shift

CACHE_TTL_SECONDS = 300


def resolve_period(
    month: int | None, year: int | None, start_date: date | None, end_date: date | None
) -> tuple[date, date]:
    has_month_year = month is not None and year is not None
    has_range = start_date is not None and end_date is not None
    if has_month_year == has_range:
        raise AppError(400, "INVALID_PERIOD", "Phải truyền đúng 1 trong 2: (month, year) hoặc (start_date, end_date)")

    if has_month_year:
        last_day = calendar.monthrange(year, month)[1]
        start_date = date(year, month, 1)
        end_date = date(year, month, last_day)

    if start_date > end_date:
        raise AppError(400, "INVALID_PERIOD", "start_date phải nhỏ hơn hoặc bằng end_date")

    return start_date, end_date


def _period_label(start_date: date, end_date: date) -> str:
    return f"{start_date.strftime('%d/%m/%Y')} - {end_date.strftime('%d/%m/%Y')}"


async def _scoped_employees(db: AsyncSession, dept_id: str | None, emp_id: str | None) -> list[Employee]:
    stmt = select(Employee).where(Employee.is_active == True, Employee.shift_id.is_not(None))  # noqa: E712
    if dept_id is not None:
        stmt = stmt.where(Employee.department_id == dept_id)
    if emp_id is not None:
        stmt = stmt.where(Employee.id == emp_id)
    return (await db.execute(stmt)).scalars().all()


async def get_monthly_report(
    db: AsyncSession, start_date: date, end_date: date, dept_id: str | None = None, emp_id: str | None = None
) -> dict:
    employees = await _scoped_employees(db, dept_id, emp_id)
    if not employees:
        return {"period": _period_label(start_date, end_date), "records": []}

    dept_ids = {e.department_id for e in employees if e.department_id is not None}
    departments = (
        (await db.execute(select(Department).where(Department.id.in_(dept_ids)))).scalars().all() if dept_ids else []
    )
    dept_by_id = {d.id: d for d in departments}

    shift_ids = {e.shift_id for e in employees}
    shifts = (await db.execute(select(Shift).where(Shift.id.in_(shift_ids)))).scalars().all() if shift_ids else []
    shift_by_id = {s.id: s for s in shifts}

    emp_ids = [e.id for e in employees]
    records = (
        await db.execute(
            select(AttendanceRecord).where(
                AttendanceRecord.employee_id.in_(emp_ids),
                AttendanceRecord.date >= start_date,
                AttendanceRecord.date <= end_date,
            )
        )
    ).scalars().all()
    records_by_emp: dict = {}
    for r in records:
        records_by_emp.setdefault(r.employee_id, []).append(r)

    period_days = [start_date + timedelta(days=i) for i in range((end_date - start_date).days + 1)]

    result_records = []
    for emp in employees:
        dept = dept_by_id.get(emp.department_id) if emp.department_id else None
        shift = shift_by_id.get(emp.shift_id)
        counts = {"on_time": 0, "late": 0, "absent": 0, "incomplete": 0}
        for r in records_by_emp.get(emp.id, []):
            if r.status in counts:
                counts[r.status] += 1
        total_working_days = sum(1 for d in period_days if shift and d.isoweekday() in shift.working_days)
        result_records.append(
            {
                "employee": {"id": str(emp.id), "full_name": emp.full_name},
                "department": dept.name if dept else None,
                "shift": shift.name if shift else None,
                "on_time": counts["on_time"],
                "late": counts["late"],
                "absent": counts["absent"],
                "incomplete": counts["incomplete"],
                "total_working_days": total_working_days,
            }
        )
    return {"period": _period_label(start_date, end_date), "records": result_records}


async def get_monthly_report_cached(
    db: AsyncSession, start_date: date, end_date: date, dept_id: str | None, emp_id: str | None
) -> dict:
    redis = get_redis()
    key = f"reports:monthly:{start_date.isoformat()}:{end_date.isoformat()}:{dept_id or 'all'}:{emp_id or 'all'}"
    cached = await redis.get(key)
    if cached is not None:
        return json.loads(cached)

    result = await get_monthly_report(db, start_date, end_date, dept_id, emp_id)
    await redis.set(key, json.dumps(result), ex=CACHE_TTL_SECONDS)
    return result


def _shift_standard_hours(shift: Shift) -> float:
    start = datetime.combine(date(2000, 1, 1), shift.start_time)
    end = datetime.combine(date(2000, 1, 1), shift.end_time)
    if end <= start:
        end += timedelta(days=1)
    return (end - start).total_seconds() / 3600


async def get_overtime_report(
    db: AsyncSession, start_date: date, end_date: date, dept_id: str | None = None, emp_id: str | None = None
) -> dict:
    employees = await _scoped_employees(db, dept_id, emp_id)
    if not employees:
        return {"period": _period_label(start_date, end_date), "records": []}

    dept_ids = {e.department_id for e in employees if e.department_id is not None}
    departments = (
        (await db.execute(select(Department).where(Department.id.in_(dept_ids)))).scalars().all() if dept_ids else []
    )
    dept_by_id = {d.id: d for d in departments}

    emp_by_id = {e.id: e for e in employees}
    emp_ids = list(emp_by_id.keys())
    records = (
        await db.execute(
            select(AttendanceRecord).where(
                AttendanceRecord.employee_id.in_(emp_ids),
                AttendanceRecord.date >= start_date,
                AttendanceRecord.date <= end_date,
                AttendanceRecord.check_in_time.is_not(None),
                AttendanceRecord.check_out_time.is_not(None),
            )
        )
    ).scalars().all()

    record_shift_ids = {r.shift_id for r in records}
    shifts = (
        (await db.execute(select(Shift).where(Shift.id.in_(record_shift_ids)))).scalars().all()
        if record_shift_ids else []
    )
    shift_by_id = {s.id: s for s in shifts}

    # Also resolve each employee's *current* shift for display (an employee with zero
    # qualifying OT records still gets a 0/0 row, using their current shift's name).
    current_shift_ids = {e.shift_id for e in employees}
    current_shifts = (
        (await db.execute(select(Shift).where(Shift.id.in_(current_shift_ids)))).scalars().all()
        if current_shift_ids else []
    )
    current_shift_by_id = {s.id: s for s in current_shifts}

    days_by_emp: dict = {}
    hours_by_emp: dict = {}
    for r in records:
        shift = shift_by_id.get(r.shift_id)
        if shift is None:
            continue
        worked_hours = (r.check_out_time - r.check_in_time).total_seconds() / 3600
        if r.date.isoweekday() in shift.working_days:
            ot_hours = max(0.0, worked_hours - _shift_standard_hours(shift))
        else:
            ot_hours = worked_hours
        if ot_hours > 0:
            days_by_emp[r.employee_id] = days_by_emp.get(r.employee_id, 0) + 1
            hours_by_emp[r.employee_id] = hours_by_emp.get(r.employee_id, 0.0) + ot_hours

    result_records = []
    for emp in employees:
        dept = dept_by_id.get(emp.department_id) if emp.department_id else None
        shift = current_shift_by_id.get(emp.shift_id)
        result_records.append(
            {
                "employee": {"id": str(emp.id), "full_name": emp.full_name},
                "department": dept.name if dept else None,
                "shift": shift.name if shift else None,
                "days": days_by_emp.get(emp.id, 0),
                "hours": round(hours_by_emp.get(emp.id, 0.0), 2),
            }
        )
    return {"period": _period_label(start_date, end_date), "records": result_records}


async def get_report_trend(
    db: AsyncSession, months: int, dept_id: str | None, emp_id: str | None, today: date | None = None
) -> dict:
    today = today or date.today()
    result_months = []
    for i in range(months - 1, -1, -1):
        y = today.year
        m = today.month - i
        while m < 1:
            m += 12
            y -= 1
        start = date(y, m, 1)
        last_day = calendar.monthrange(y, m)[1]
        end = date(y, m, last_day)

        monthly = await get_monthly_report_cached(db, start, end, dept_id, emp_id)
        overtime = await get_overtime_report(db, start, end, dept_id, emp_id)

        on_time = sum(r["on_time"] for r in monthly["records"])
        late = sum(r["late"] for r in monthly["records"])
        absent = sum(r["absent"] for r in monthly["records"])
        incomplete = sum(r["incomplete"] for r in monthly["records"])
        overtime_hours = round(sum(r["hours"] for r in overtime["records"]), 1)

        result_months.append({
            "month": m,
            "year": y,
            "label": f"{m:02d}/{y}",
            "on_time": on_time,
            "late": late,
            "absent": absent,
            "incomplete": incomplete,
            "overtime_hours": overtime_hours,
        })
    return {"months": result_months}
