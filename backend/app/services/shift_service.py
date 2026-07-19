import uuid
from datetime import datetime, time, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.models.shift import Shift


def _parse_time(value: str) -> time:
    hh, mm = value.split(":")
    return time(int(hh), int(mm))


async def list_shifts(db: AsyncSession, is_active: bool = True) -> list[Shift]:
    result = await db.execute(select(Shift).where(Shift.is_active == is_active).order_by(Shift.name))
    return list(result.scalars().all())


async def set_as_default(db: AsyncSession, shift_id: uuid.UUID) -> None:
    await db.execute(update(Shift).where(Shift.id != shift_id).values(is_default=False))


async def create_shift(
    db: AsyncSession,
    name: str,
    start_time: str,
    end_time: str,
    tolerance_minutes: int,
    working_days: list[int],
    is_overnight: bool,
    is_default: bool,
) -> Shift:
    shift = Shift(
        id=uuid.uuid4(),
        name=name,
        start_time=_parse_time(start_time),
        end_time=_parse_time(end_time),
        tolerance_minutes=tolerance_minutes,
        working_days=working_days,
        is_overnight=is_overnight,
        is_default=False,
        is_active=True,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(shift)
    await db.flush()

    if is_default:
        await set_as_default(db, shift.id)
        shift.is_default = True

    await db.commit()
    await db.refresh(shift)
    return shift


async def get_shift_or_404(db: AsyncSession, shift_id: str) -> Shift:
    shift = await db.get(Shift, shift_id)
    if shift is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy ca làm")
    return shift


async def update_shift(db: AsyncSession, shift_id: str, **fields) -> Shift:
    shift = await get_shift_or_404(db, shift_id)
    make_default = fields.pop("is_default", None)

    for key, value in fields.items():
        if value is not None:
            if key in ("start_time", "end_time"):
                value = _parse_time(value)
            setattr(shift, key, value)

    if make_default is True:
        await set_as_default(db, shift.id)
        shift.is_default = True
    elif make_default is False:
        shift.is_default = False

    shift.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(shift)
    return shift


def to_shift_out(shift: Shift) -> dict:
    return {
        "id": str(shift.id),
        "name": shift.name,
        "start_time": shift.start_time.strftime("%H:%M"),
        "end_time": shift.end_time.strftime("%H:%M"),
        "tolerance_minutes": shift.tolerance_minutes,
        "working_days": list(shift.working_days),
        "is_overnight": shift.is_overnight,
        "is_default": shift.is_default,
        "is_active": shift.is_active,
    }
