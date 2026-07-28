import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.models.employee import Employee
from app.models.leave_allocation import LeaveAllocation
from app.models.leave_request import LeaveRequest
from app.models.leave_type import LeaveType


async def create_allocations(
    db: AsyncSession,
    employee_ids: list[str],
    leave_type_id: str,
    days_granted: float,
    valid_from: date,
    valid_to: date,
    note: str | None,
    created_by: str,
) -> list[LeaveAllocation]:
    leave_type = await db.get(LeaveType, leave_type_id)
    if leave_type is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy loại ngày nghỉ")
    if valid_to < valid_from:
        raise AppError(400, "INVALID_DATE_RANGE", "Ngày hết hạn phải sau ngày bắt đầu")
    if not employee_ids:
        raise AppError(400, "NO_EMPLOYEES", "Phải chọn ít nhất 1 nhân viên")
    if days_granted <= 0:
        raise AppError(400, "INVALID_DAYS_GRANTED", "Số ngày cấp phải lớn hơn 0")

    now = datetime.now(timezone.utc)
    allocations = []
    for employee_id in employee_ids:
        allocation = LeaveAllocation(
            id=uuid.uuid4(), employee_id=employee_id, leave_type_id=leave_type_id,
            days_granted=Decimal(str(days_granted)), valid_from=valid_from, valid_to=valid_to,
            note=note, created_by=created_by, created_at=now,
        )
        db.add(allocation)
        allocations.append(allocation)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        if "leave_allocations_employee_id_fkey" in str(exc.orig):
            raise AppError(404, "NOT_FOUND", "Không tìm thấy nhân viên")
        raise
    for a in allocations:
        await db.refresh(a)
    return allocations


async def get_leave_balance(db: AsyncSession, employee_id: str, leave_type_id: str, as_of: date) -> Decimal:
    granted = (
        await db.execute(
            select(func.coalesce(func.sum(LeaveAllocation.days_granted), 0)).where(
                LeaveAllocation.employee_id == employee_id,
                LeaveAllocation.leave_type_id == leave_type_id,
                LeaveAllocation.valid_from <= as_of,
                LeaveAllocation.valid_to >= as_of,
            )
        )
    ).scalar_one()
    used = (
        await db.execute(
            select(func.coalesce(func.sum(LeaveRequest.days_count), 0)).where(
                LeaveRequest.employee_id == employee_id,
                LeaveRequest.leave_type_id == leave_type_id,
                LeaveRequest.status.in_(("pending", "approved")),
            )
        )
    ).scalar_one()
    return Decimal(granted) - Decimal(used)


async def list_balance_summary(db: AsyncSession, as_of: date) -> list[dict]:
    granted_rows = (
        await db.execute(
            select(
                LeaveAllocation.employee_id, LeaveAllocation.leave_type_id,
                func.sum(LeaveAllocation.days_granted).label("granted"),
            )
            .where(LeaveAllocation.valid_from <= as_of, LeaveAllocation.valid_to >= as_of)
            .group_by(LeaveAllocation.employee_id, LeaveAllocation.leave_type_id)
        )
    ).all()
    used_rows = (
        await db.execute(
            select(
                LeaveRequest.employee_id, LeaveRequest.leave_type_id,
                func.sum(LeaveRequest.days_count).label("used"),
            )
            .where(LeaveRequest.status.in_(("pending", "approved")))
            .group_by(LeaveRequest.employee_id, LeaveRequest.leave_type_id)
        )
    ).all()
    used_by_pair = {(r.employee_id, r.leave_type_id): r.used for r in used_rows}

    employees = (await db.execute(select(Employee).where(Employee.is_active == True))).scalars().all()  # noqa: E712
    emp_by_id = {e.id: e for e in employees}
    leave_types = (await db.execute(select(LeaveType))).scalars().all()
    type_by_id = {t.id: t for t in leave_types}

    rows = []
    for r in granted_rows:
        emp = emp_by_id.get(r.employee_id)
        leave_type = type_by_id.get(r.leave_type_id)
        if emp is None or leave_type is None:
            continue
        used = used_by_pair.get((r.employee_id, r.leave_type_id), Decimal(0))
        rows.append(
            {
                "employee": {"id": str(emp.id), "full_name": emp.full_name},
                "leave_type": {"id": str(leave_type.id), "name": leave_type.name, "color": leave_type.color},
                "days_granted": float(r.granted),
                "days_used": float(used),
                "days_remaining": float(Decimal(r.granted) - Decimal(used)),
            }
        )
    rows.sort(key=lambda r: r["employee"]["full_name"])
    return rows


def to_allocation_out(allocation: LeaveAllocation) -> dict:
    return {
        "id": str(allocation.id),
        "employee_id": str(allocation.employee_id),
        "leave_type_id": str(allocation.leave_type_id),
        "days_granted": float(allocation.days_granted),
        "valid_from": allocation.valid_from.isoformat(),
        "valid_to": allocation.valid_to.isoformat(),
        "note": allocation.note,
    }
