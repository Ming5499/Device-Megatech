import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.models.checkin_location import CheckinLocation


async def list_locations(db: AsyncSession, approval_status: str | None = None) -> list[CheckinLocation]:
    stmt = select(CheckinLocation).order_by(CheckinLocation.created_at.desc())
    if approval_status is not None:
        stmt = stmt.where(CheckinLocation.approval_status == approval_status)
    return list((await db.execute(stmt)).scalars().all())


async def create_location_by_hr(
    db: AsyncSession, name: str, address: str | None, latitude: float, longitude: float
) -> CheckinLocation:
    location = CheckinLocation(
        id=uuid.uuid4(), name=name, address=address, latitude=latitude, longitude=longitude,
        approval_status="approved", created_by=None, created_at=datetime.now(timezone.utc),
    )
    db.add(location)
    await db.commit()
    await db.refresh(location)
    return location


async def register_location_by_employee(
    db: AsyncSession, employee_id: str, name: str, address: str | None, latitude: float, longitude: float
) -> CheckinLocation:
    location = CheckinLocation(
        id=uuid.uuid4(), name=name, address=address, latitude=latitude, longitude=longitude,
        approval_status="pending", created_by=employee_id, created_at=datetime.now(timezone.utc),
    )
    db.add(location)
    await db.commit()
    await db.refresh(location)
    return location


async def set_approval_status(db: AsyncSession, location_id: str, approval_status: str) -> CheckinLocation:
    location = await db.get(CheckinLocation, location_id)
    if location is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy địa điểm")
    location.approval_status = approval_status
    await db.commit()
    await db.refresh(location)
    return location


def to_location_out(location: CheckinLocation) -> dict:
    return {
        "id": str(location.id),
        "name": location.name,
        "address": location.address,
        "latitude": float(location.latitude),
        "longitude": float(location.longitude),
        "approval_status": location.approval_status,
        "created_by": str(location.created_by) if location.created_by else None,
    }
