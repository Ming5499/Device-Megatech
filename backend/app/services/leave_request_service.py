import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.models.department import Department
from app.models.employee import Employee
from app.models.leave_request import LeaveRequest
from app.models.leave_type import LeaveType
from app.services.leave_allocation_service import get_leave_balance


def calculate_days_count(date_from: date, date_to: date, half_day: str | None) -> Decimal:
    if half_day is not None:
        return Decimal("0.5")
    return Decimal((date_to - date_from).days + 1)


async def _has_overlap(db: AsyncSession, employee_id: str, date_from: date, date_to: date, half_day: str | None) -> bool:
    result = await db.execute(
        select(LeaveRequest).where(
            LeaveRequest.employee_id == employee_id,
            LeaveRequest.status.in_(("pending", "approved")),
            LeaveRequest.date_from <= date_to,
            LeaveRequest.date_to >= date_from,
        )
    )
    for existing in result.scalars().all():
        # Two half-day requests on the SAME single day in DIFFERENT buổi (sáng/chiều) do not
        # conflict -- everything else that shares a date range does (spec §1.3: "kể cả nửa ngày
        # trùng buổi" -- only same-buổi half-day requests are rejected as overlapping).
        both_half_day_same_single_date = (
            half_day is not None
            and existing.half_day is not None
            and date_from == date_to
            and existing.date_from == existing.date_to == date_from
        )
        if both_half_day_same_single_date and half_day != existing.half_day:
            continue
        return True
    return False


async def create_leave_request(
    db: AsyncSession,
    requesting_employee_id: str,
    requesting_role: str,
    target_employee_id: str | None,
    leave_type_id: str,
    date_from: date,
    date_to: date,
    half_day: str | None,
    reason: str | None,
) -> LeaveRequest:
    # Defense in depth: only HR/DIRECTOR may submit on behalf of someone else -- an
    # EMPLOYEE/GUARD-supplied employee_id is never trusted, always overridden to self.
    employee_id = target_employee_id if (requesting_role in ("HR", "DIRECTOR") and target_employee_id) else requesting_employee_id

    if date_to < date_from:
        raise AppError(400, "INVALID_DATE_RANGE", "Ngày kết thúc phải sau ngày bắt đầu")
    if half_day is not None:
        if half_day not in ("morning", "afternoon"):
            raise AppError(400, "INVALID_HALF_DAY", "half_day phải là morning hoặc afternoon")
        if date_from != date_to:
            raise AppError(400, "INVALID_HALF_DAY", "Nghỉ nửa ngày chỉ áp dụng cho 1 ngày")

    # An HR/DIRECTOR caller can pass an arbitrary employee_id to submit on someone else's
    # behalf -- verify it refers to a real employee before any further checks, otherwise a
    # bogus id would sail through overlap/balance checks (which tolerate "no rows found") and
    # only fail at INSERT time as an unhandled FK violation (500).
    employee = await db.get(Employee, employee_id)
    if employee is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy nhân viên")

    leave_type = await db.get(LeaveType, leave_type_id)
    if leave_type is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy loại ngày nghỉ")

    if await _has_overlap(db, employee_id, date_from, date_to, half_day):
        raise AppError(409, "OVERLAPPING_REQUEST", "Đã có đơn nghỉ khác trùng ngày")

    days_count = calculate_days_count(date_from, date_to, half_day)

    if leave_type.requires_allocation:
        balance = await get_leave_balance(db, employee_id, leave_type_id, date_from)
        if days_count > balance:
            raise AppError(400, "INSUFFICIENT_BALANCE", f"Không đủ số ngày nghỉ còn lại (còn {balance} ngày)")

    now = datetime.now(timezone.utc)
    request = LeaveRequest(
        id=uuid.uuid4(), employee_id=employee_id, leave_type_id=leave_type_id,
        date_from=date_from, date_to=date_to, half_day=half_day, days_count=days_count,
        reason=reason, status="pending", created_by=requesting_employee_id, created_at=now,
    )
    db.add(request)
    await db.commit()
    await db.refresh(request)
    return request


async def list_leave_requests(
    db: AsyncSession, emp_id: str | None, status: str | None, dept_id: str | None
) -> list[dict]:
    stmt = select(LeaveRequest)
    if emp_id is not None:
        stmt = stmt.where(LeaveRequest.employee_id == emp_id)
    if status is not None:
        stmt = stmt.where(LeaveRequest.status == status)
    stmt = stmt.order_by(LeaveRequest.created_at.desc())
    requests = (await db.execute(stmt)).scalars().all()
    if not requests:
        return []

    emp_ids = {r.employee_id for r in requests}
    employees = (await db.execute(select(Employee).where(Employee.id.in_(emp_ids)))).scalars().all()
    emp_by_id = {e.id: e for e in employees}

    if dept_id is not None:
        requests = [r for r in requests if emp_by_id.get(r.employee_id) and str(emp_by_id[r.employee_id].department_id) == dept_id]

    type_ids = {r.leave_type_id for r in requests}
    leave_types = (await db.execute(select(LeaveType).where(LeaveType.id.in_(type_ids)))).scalars().all() if type_ids else []
    type_by_id = {t.id: t for t in leave_types}

    dept_ids = {e.department_id for e in employees if e.department_id is not None}
    departments = (await db.execute(select(Department).where(Department.id.in_(dept_ids)))).scalars().all() if dept_ids else []
    dept_by_id = {d.id: d for d in departments}

    rows = []
    for r in requests:
        emp = emp_by_id.get(r.employee_id)
        leave_type = type_by_id.get(r.leave_type_id)
        dept = dept_by_id.get(emp.department_id) if emp and emp.department_id else None
        rows.append(
            {
                "id": str(r.id),
                "employee": {"id": str(emp.id), "full_name": emp.full_name} if emp else None,
                "department": dept.name if dept else None,
                "leave_type": {"id": str(leave_type.id), "name": leave_type.name, "color": leave_type.color} if leave_type else None,
                "date_from": r.date_from.isoformat(),
                "date_to": r.date_to.isoformat(),
                "half_day": r.half_day,
                "days_count": float(r.days_count),
                "reason": r.reason,
                "status": r.status,
            }
        )
    return rows


async def set_leave_request_status(db: AsyncSession, request_id: str, status: str, reviewed_by: str) -> LeaveRequest:
    if status not in ("approved", "rejected"):
        raise AppError(400, "INVALID_STATUS", "status phải là approved hoặc rejected")
    request = await db.get(LeaveRequest, request_id)
    if request is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy đơn nghỉ phép")
    request.status = status
    request.reviewed_by = reviewed_by
    request.reviewed_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(request)
    return request


async def get_employees_on_leave(db: AsyncSession, employee_ids: list, query_date: date) -> set:
    if not employee_ids:
        return set()
    result = await db.execute(
        select(LeaveRequest.employee_id).where(
            LeaveRequest.employee_id.in_(employee_ids),
            LeaveRequest.status == "approved",
            LeaveRequest.date_from <= query_date,
            LeaveRequest.date_to >= query_date,
        )
    )
    return {row[0] for row in result.all()}


async def get_yearly_overview(db: AsyncSession, year: int) -> list[dict]:
    year_start = date(year, 1, 1)
    year_end = date(year, 12, 31)
    requests = (
        await db.execute(
            select(LeaveRequest).where(LeaveRequest.date_from <= year_end, LeaveRequest.date_to >= year_start)
        )
    ).scalars().all()

    days = []
    for r in requests:
        d = max(r.date_from, year_start)
        end = min(r.date_to, year_end)
        while d <= end:
            days.append({"date": d.isoformat(), "status": r.status})
            d += timedelta(days=1)
    return days
