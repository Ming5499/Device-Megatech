from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_employee, require_role
from app.db.deps import get_db
from app.schemas.common import success_response
from app.schemas.leave_type import LeaveTypeCreate, LeaveTypeUpdate
from app.services import leave_type_service

router = APIRouter(prefix="/api/leave-types", tags=["leave-types"])


@router.get("")
async def list_leave_types(
    is_active: bool = Query(default=True),
    current: dict = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
):
    rows = await leave_type_service.list_leave_types(db, is_active=is_active)
    return success_response([leave_type_service.to_leave_type_out(r) for r in rows])


@router.post("")
async def create_leave_type(
    payload: LeaveTypeCreate,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    leave_type = await leave_type_service.create_leave_type(db, payload.name, payload.color, payload.requires_allocation)
    return success_response(leave_type_service.to_leave_type_out(leave_type))


@router.patch("/{leave_type_id}")
async def update_leave_type(
    leave_type_id: str,
    payload: LeaveTypeUpdate,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    leave_type = await leave_type_service.update_leave_type(db, leave_type_id, **payload.model_dump(exclude_unset=True))
    return success_response(leave_type_service.to_leave_type_out(leave_type))
