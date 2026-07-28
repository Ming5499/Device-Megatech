import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.models.leave_type import LeaveType


async def list_leave_types(db: AsyncSession, is_active: bool = True) -> list[LeaveType]:
    result = await db.execute(select(LeaveType).where(LeaveType.is_active == is_active).order_by(LeaveType.name))
    return list(result.scalars().all())


async def create_leave_type(db: AsyncSession, name: str, color: str, requires_allocation: bool) -> LeaveType:
    leave_type = LeaveType(
        id=uuid.uuid4(), name=name, color=color, requires_allocation=requires_allocation,
        is_active=True, created_at=datetime.now(timezone.utc),
    )
    db.add(leave_type)
    await db.commit()
    await db.refresh(leave_type)
    return leave_type


async def get_leave_type_or_404(db: AsyncSession, leave_type_id: str) -> LeaveType:
    leave_type = await db.get(LeaveType, leave_type_id)
    if leave_type is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy loại ngày nghỉ")
    return leave_type


async def update_leave_type(db: AsyncSession, leave_type_id: str, **fields) -> LeaveType:
    leave_type = await get_leave_type_or_404(db, leave_type_id)
    for key, value in fields.items():
        if value is not None:
            setattr(leave_type, key, value)
    await db.commit()
    await db.refresh(leave_type)
    return leave_type


def to_leave_type_out(leave_type: LeaveType) -> dict:
    return {
        "id": str(leave_type.id),
        "name": leave_type.name,
        "color": leave_type.color,
        "requires_allocation": leave_type.requires_allocation,
        "is_active": leave_type.is_active,
    }
