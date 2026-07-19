import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.models.office import Office


async def list_offices(db: AsyncSession, is_active: bool = True) -> list[Office]:
    result = await db.execute(select(Office).where(Office.is_active == is_active).order_by(Office.name))
    return list(result.scalars().all())


async def create_office(
    db: AsyncSession, name: str, address: str | None, latitude: float | None, longitude: float | None, gps_radius_meters: int | None
) -> Office:
    office = Office(
        id=uuid.uuid4(),
        name=name,
        address=address,
        latitude=latitude,
        longitude=longitude,
        gps_radius_meters=gps_radius_meters,
        is_active=True,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(office)
    await db.commit()
    await db.refresh(office)
    return office


async def get_office_or_404(db: AsyncSession, office_id: str) -> Office:
    office = await db.get(Office, office_id)
    if office is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy cơ sở")
    return office


async def update_office(db: AsyncSession, office_id: str, **fields) -> Office:
    office = await get_office_or_404(db, office_id)
    for key, value in fields.items():
        if value is not None:
            setattr(office, key, value)
    office.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(office)
    return office


def to_office_out(office: Office) -> dict:
    return {
        "id": str(office.id),
        "name": office.name,
        "address": office.address,
        "latitude": float(office.latitude) if office.latitude is not None else None,
        "longitude": float(office.longitude) if office.longitude is not None else None,
        "gps_radius_meters": office.gps_radius_meters,
        "is_active": office.is_active,
    }
