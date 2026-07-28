import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis_client import get_redis
from app.models.attendance_record import AttendanceRecord
from app.models.department import Department
from app.models.employee import Employee
from app.models.shift import Shift
from app.services.holiday_service import is_holiday
from app.services.leave_request_service import get_employees_on_leave

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
CACHE_KEY = "dashboard:summary"
CACHE_TTL_SECONDS = 30


async def get_dashboard_summary(db: AsyncSession) -> dict:
    # docs/API_Doc_Fuwa_AMS_v1.0.md §3.1: "Cache 30 giây" -- this endpoint is polled repeatedly
    # by a live dashboard UI; the task brief silently omitted this requirement (logged as a gap
    # in docs/decisions.md, 2026-07-21, [backend, performance]). A short Redis TTL cache is
    # sufficient -- KPI numbers 30s stale are acceptable for a dashboard, and this avoids the
    # 6+ queries in _compute_dashboard_summary on every single request.
    redis = get_redis()
    cached = await redis.get(CACHE_KEY)
    if cached is not None:
        return json.loads(cached)

    summary = await _compute_dashboard_summary(db)
    await redis.set(CACHE_KEY, json.dumps(summary), ex=CACHE_TTL_SECONDS)
    return summary


async def _compute_dashboard_summary(db: AsyncSession, now: datetime | None = None) -> dict:
    now = now or datetime.now(VN_TZ)
    today = now.date()
    yesterday = today - timedelta(days=1)
    isoweekday = today.isoweekday()
    isoweekday_yesterday = yesterday.isoweekday()

    total_employees = (
        await db.execute(select(func.count()).select_from(Employee).where(Employee.is_active == True))  # noqa: E712
    ).scalar_one()

    records = (
        await db.execute(select(AttendanceRecord).where(AttendanceRecord.date == today))
    ).scalars().all()

    on_time = sum(1 for r in records if r.type != "remote" and r.status == "on_time")
    late = sum(1 for r in records if r.type != "remote" and r.status == "late")
    remote = sum(1 for r in records if r.type == "remote")
    pending_review_count = sum(1 for r in records if r.review_status == "pending")
    is_holiday_today = await is_holiday(db, today)

    employees_with_shift = (
        await db.execute(
            select(Employee).where(Employee.is_active == True, Employee.shift_id.is_not(None))  # noqa: E712
        )
    ).scalars().all()
    shift_ids = {e.shift_id for e in employees_with_shift}
    shifts = (await db.execute(select(Shift).where(Shift.id.in_(shift_ids)))).scalars().all() if shift_ids else []
    shift_by_id = {s.id: s for s in shifts}
    on_leave_today = await get_employees_on_leave(db, [e.id for e in employees_with_shift], today) if not is_holiday_today else set()

    record_emp_ids = {r.employee_id for r in records}
    absent_record_emp_ids = {r.employee_id for r in records if r.status == "absent"}
    absent = sum(
        1
        for e in employees_with_shift
        if e.shift_id in shift_by_id
        and isoweekday in shift_by_id[e.shift_id].working_days
        and (e.id not in record_emp_ids or e.id in absent_record_emp_ids)
        and not is_holiday_today
        and e.id not in on_leave_today
    )

    checked_in_today_emp_ids = {r.employee_id for r in records if r.check_in_time is not None}

    overnight_shift_ids = {s.id for s in shifts if s.is_overnight}
    yesterday_records = []
    if overnight_shift_ids:
        yesterday_records = (
            await db.execute(
                select(AttendanceRecord).where(
                    AttendanceRecord.date == yesterday,
                    AttendanceRecord.shift_id.in_(overnight_shift_ids),
                )
            )
        ).scalars().all()
    checked_in_yesterday_emp_ids = {r.employee_id for r in yesterday_records if r.check_in_time is not None}
    excused_yesterday_emp_ids = {r.employee_id for r in yesterday_records if r.status == "absent"}

    late_no_checkin_ids = set()
    for e in employees_with_shift:
        shift = shift_by_id.get(e.shift_id)
        if shift is None:
            continue

        if isoweekday in shift.working_days:
            start_dt = datetime.combine(today, shift.start_time, tzinfo=VN_TZ)
            if (
                now >= start_dt + timedelta(minutes=30)
                and e.id not in checked_in_today_emp_ids
                and e.id not in absent_record_emp_ids
            ):
                late_no_checkin_ids.add(e.id)

        if shift.is_overnight and isoweekday_yesterday in shift.working_days:
            start_dt = datetime.combine(yesterday, shift.start_time, tzinfo=VN_TZ)
            if (
                now >= start_dt + timedelta(minutes=30)
                and e.id not in checked_in_yesterday_emp_ids
                and e.id not in excused_yesterday_emp_ids
            ):
                late_no_checkin_ids.add(e.id)

    late_no_checkin = len(late_no_checkin_ids)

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
            "late_no_checkin": late_no_checkin,
            "pending_review_count": pending_review_count,
        },
        "recent_checkins": recent_checkins,
        "shifts_today": shifts_today,
        "by_department": by_department,
    }
