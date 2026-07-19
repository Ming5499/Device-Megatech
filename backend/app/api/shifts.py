from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.deps import get_db
from app.schemas.common import success_response
from app.schemas.shift import ShiftCreate, ShiftUpdate
from app.services import shift_service

router = APIRouter(prefix="/api/shifts", tags=["shifts"])


@router.get("")
async def list_shifts(
    is_active: bool = True,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    rows = await shift_service.list_shifts(db, is_active=is_active)
    return success_response([shift_service.to_shift_out(r) for r in rows])


@router.post("")
async def create_shift(
    payload: ShiftCreate,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    shift = await shift_service.create_shift(
        db,
        payload.name,
        payload.start_time,
        payload.end_time,
        payload.tolerance_minutes,
        payload.working_days,
        payload.is_overnight,
        payload.is_default,
    )
    return success_response(shift_service.to_shift_out(shift))


@router.patch("/{shift_id}")
async def update_shift(
    shift_id: str,
    payload: ShiftUpdate,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    shift = await shift_service.update_shift(db, shift_id, **payload.model_dump(exclude_unset=True))
    return success_response(shift_service.to_shift_out(shift))
