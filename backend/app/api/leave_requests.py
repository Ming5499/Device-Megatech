from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_employee, require_role
from app.db.deps import get_db
from app.schemas.common import success_response
from app.schemas.leave_request import LeaveRequestCreate, LeaveRequestReview
from app.services import leave_request_service

router = APIRouter(prefix="/api/leave-requests", tags=["leave-requests"])


@router.get("")
async def list_leave_requests(
    status: str | None = Query(default=None),
    dept_id: str | None = None,
    emp_id: str | None = None,
    current: dict = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
):
    if current["role"] in ("EMPLOYEE", "GUARD"):
        effective_emp_id = current["id"]
        effective_dept_id = None
    else:
        effective_emp_id = emp_id
        effective_dept_id = dept_id
    rows = await leave_request_service.list_leave_requests(db, effective_emp_id, status, effective_dept_id)
    return success_response(rows)


@router.post("")
async def create_leave_request(
    payload: LeaveRequestCreate,
    current: dict = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
):
    request = await leave_request_service.create_leave_request(
        db, current["id"], current["role"], payload.employee_id, payload.leave_type_id,
        payload.date_from, payload.date_to, payload.half_day, payload.reason,
    )
    return success_response({"id": str(request.id), "status": request.status, "days_count": float(request.days_count)})


@router.get("/overview")
async def get_overview(
    year: int = Query(...),
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    days = await leave_request_service.get_yearly_overview(db, year)
    return success_response(days)


@router.patch("/{request_id}/review")
async def review_leave_request(
    request_id: str,
    payload: LeaveRequestReview,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    request = await leave_request_service.set_leave_request_status(db, request_id, payload.status, current["id"])
    return success_response({"id": str(request.id), "status": request.status})
