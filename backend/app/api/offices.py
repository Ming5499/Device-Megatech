from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.deps import get_db
from app.schemas.common import success_response
from app.schemas.office import OfficeCreate, OfficeUpdate
from app.services import office_service

router = APIRouter(prefix="/api/offices", tags=["offices"])


@router.get("")
async def list_offices(
    is_active: bool = True,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    rows = await office_service.list_offices(db, is_active=is_active)
    return success_response([office_service.to_office_out(r) for r in rows])


@router.post("")
async def create_office(
    payload: OfficeCreate,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    office = await office_service.create_office(
        db, payload.name, payload.address, payload.latitude, payload.longitude, payload.gps_radius_meters
    )
    return success_response(office_service.to_office_out(office))


@router.patch("/{office_id}")
async def update_office(
    office_id: str,
    payload: OfficeUpdate,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    office = await office_service.update_office(db, office_id, **payload.model_dump(exclude_unset=True))
    return success_response(office_service.to_office_out(office))
