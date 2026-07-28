from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_employee, require_role
from app.db.deps import get_db
from app.schemas.common import success_response
from app.schemas.holiday import HolidayCreate, HolidayUpdate
from app.services import holiday_service

router = APIRouter(prefix="/api/holidays", tags=["holidays"])


@router.get("")
async def list_holidays(
    is_active: bool = Query(default=True),
    current: dict = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
):
    rows = await holiday_service.list_holidays(db, is_active=is_active)
    return success_response([holiday_service.to_holiday_out(r) for r in rows])


@router.post("")
async def create_holiday(
    payload: HolidayCreate,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    holiday = await holiday_service.create_holiday(db, payload.name, payload.date_from, payload.date_to)
    return success_response(holiday_service.to_holiday_out(holiday))


@router.patch("/{holiday_id}")
async def update_holiday(
    holiday_id: str,
    payload: HolidayUpdate,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    holiday = await holiday_service.update_holiday(db, holiday_id, **payload.model_dump(exclude_unset=True))
    return success_response(holiday_service.to_holiday_out(holiday))
