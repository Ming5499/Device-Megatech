from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.deps import get_db
from app.schemas.common import success_response
from app.services import report_export_service, report_service

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/monthly")
async def get_monthly(
    month: int | None = Query(default=None, ge=1, le=12),
    year: int | None = Query(default=None, ge=2000),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    dept_id: str | None = None,
    emp_id: str | None = None,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    resolved_start, resolved_end = report_service.resolve_period(month, year, start_date, end_date)
    result = await report_service.get_monthly_report_cached(db, resolved_start, resolved_end, dept_id, emp_id)
    return success_response(result)


@router.get("/overtime")
async def get_overtime(
    month: int | None = Query(default=None, ge=1, le=12),
    year: int | None = Query(default=None, ge=2000),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    dept_id: str | None = None,
    emp_id: str | None = None,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    resolved_start, resolved_end = report_service.resolve_period(month, year, start_date, end_date)
    result = await report_service.get_overtime_report(db, resolved_start, resolved_end, dept_id, emp_id)
    return success_response(result)


@router.get("/monthly/export")
async def export_monthly(
    month: int | None = Query(default=None, ge=1, le=12),
    year: int | None = Query(default=None, ge=2000),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    dept_id: str | None = None,
    emp_id: str | None = None,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    resolved_start, resolved_end = report_service.resolve_period(month, year, start_date, end_date)
    result = await report_service.get_monthly_report(db, resolved_start, resolved_end, dept_id, emp_id)
    buffer = report_export_service.build_monthly_report_xlsx(result)
    filename = f"cham_cong_{resolved_start.isoformat()}_{resolved_end.isoformat()}.xlsx"
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/trend")
async def get_trend(
    months: int = Query(default=6, ge=1, le=12),
    dept_id: str | None = None,
    emp_id: str | None = None,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    result = await report_service.get_report_trend(db, months, dept_id, emp_id)
    return success_response(result)
