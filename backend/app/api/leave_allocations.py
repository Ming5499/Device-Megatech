from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.deps import get_db
from app.schemas.common import success_response
from app.schemas.leave_allocation import LeaveAllocationCreate
from app.services import leave_allocation_service, report_export_service
from app.services.attendance_service import VN_TZ
from datetime import datetime

router = APIRouter(prefix="/api/leave-allocations", tags=["leave-allocations"])


@router.get("/export")
async def export_balance(
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    today = datetime.now(VN_TZ).date()
    rows = await leave_allocation_service.list_balance_summary(db, today)
    buffer = report_export_service.build_leave_balance_xlsx(rows)
    filename = f"phan_bo_ngay_nghi_{today.isoformat()}.xlsx"
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("")
async def list_balance(
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    today = datetime.now(VN_TZ).date()
    rows = await leave_allocation_service.list_balance_summary(db, today)
    return success_response(rows)


@router.post("")
async def create_allocations(
    payload: LeaveAllocationCreate,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    allocations = await leave_allocation_service.create_allocations(
        db, payload.employee_ids, payload.leave_type_id, payload.days_granted,
        payload.valid_from, payload.valid_to, payload.note, current["id"],
    )
    return success_response([leave_allocation_service.to_allocation_out(a) for a in allocations])
