from datetime import date, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_employee
from app.db.deps import get_db
from app.services import attendance_service

router = APIRouter(prefix="/api/attendance", tags=["attendance"])


@router.get("/daily")
async def get_daily(
    date_param: date | None = Query(default=None, alias="date"),
    dept_id: str | None = None,
    shift_id: str | None = None,
    status: str | None = None,
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=50, ge=1, le=200),
    current: dict = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
):
    query_date = date_param or datetime.now(attendance_service.VN_TZ).date()
    effective_dept_id = dept_id if current["role"] in ("DIRECTOR", "HR") else None
    emp_scope = attendance_service.resolve_emp_scope(current["role"], current["id"])
    rows, total = await attendance_service.list_daily_attendance(
        db, query_date, effective_dept_id, shift_id, status, emp_scope, page, per_page
    )
    return {"success": True, "data": rows, "meta": {"total": total, "page": page, "per_page": per_page}}
