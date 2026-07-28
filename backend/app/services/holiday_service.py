import uuid
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.models.holiday import Holiday


async def list_holidays(db: AsyncSession, is_active: bool = True) -> list[Holiday]:
    result = await db.execute(select(Holiday).where(Holiday.is_active == is_active).order_by(Holiday.date_from))
    return list(result.scalars().all())


async def create_holiday(db: AsyncSession, name: str, date_from: date, date_to: date) -> Holiday:
    if date_to < date_from:
        raise AppError(400, "INVALID_DATE_RANGE", "Ngày kết thúc phải sau ngày bắt đầu")
    holiday = Holiday(
        id=uuid.uuid4(), name=name, date_from=date_from, date_to=date_to,
        is_active=True, created_at=datetime.now(timezone.utc),
    )
    db.add(holiday)
    await db.commit()
    await db.refresh(holiday)
    return holiday


async def get_holiday_or_404(db: AsyncSession, holiday_id: str) -> Holiday:
    holiday = await db.get(Holiday, holiday_id)
    if holiday is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy ngày lễ")
    return holiday


async def update_holiday(db: AsyncSession, holiday_id: str, **fields) -> Holiday:
    holiday = await get_holiday_or_404(db, holiday_id)
    for key, value in fields.items():
        if value is not None:
            setattr(holiday, key, value)
    if holiday.date_to < holiday.date_from:
        raise AppError(400, "INVALID_DATE_RANGE", "Ngày kết thúc phải sau ngày bắt đầu")
    await db.commit()
    await db.refresh(holiday)
    return holiday


async def is_holiday(db: AsyncSession, query_date: date) -> bool:
    result = await db.execute(
        select(Holiday)
        .where(Holiday.is_active == True, Holiday.date_from <= query_date, Holiday.date_to >= query_date)  # noqa: E712
        .limit(1)
    )
    return result.scalar_one_or_none() is not None


def to_holiday_out(holiday: Holiday) -> dict:
    return {
        "id": str(holiday.id),
        "name": holiday.name,
        "date_from": holiday.date_from.isoformat(),
        "date_to": holiday.date_to.isoformat(),
        "is_active": holiday.is_active,
    }
