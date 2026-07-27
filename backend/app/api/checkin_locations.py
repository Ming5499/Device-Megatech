from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.deps import get_db
from app.api.errors import AppError
from app.schemas.checkin_location import CheckinLocationCreate, CheckinLocationReview
from app.schemas.common import success_response
from app.services import checkin_location_service

router = APIRouter(prefix="/api/checkin-locations", tags=["checkin-locations"])


@router.get("")
async def list_locations(
    approval_status: str | None = Query(default=None),
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    rows = await checkin_location_service.list_locations(db, approval_status=approval_status)
    return success_response([checkin_location_service.to_location_out(r) for r in rows])


@router.post("")
async def create_location(
    payload: CheckinLocationCreate,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    location = await checkin_location_service.create_location_by_hr(
        db, payload.name, payload.address, payload.latitude, payload.longitude
    )
    return success_response(checkin_location_service.to_location_out(location))


@router.patch("/{location_id}")
async def review_location(
    location_id: str,
    payload: CheckinLocationReview,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    if payload.approval_status not in ("approved", "rejected"):
        raise AppError(400, "INVALID_STATUS", "approval_status phải là approved hoặc rejected")
    location = await checkin_location_service.set_approval_status(db, location_id, payload.approval_status)
    return success_response(checkin_location_service.to_location_out(location))
