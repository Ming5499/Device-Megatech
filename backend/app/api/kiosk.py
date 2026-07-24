from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_kiosk_context
from app.core.config import settings
from app.db.deps import get_db
from app.models.kiosk_token import KioskToken
from app.schemas.common import success_response
from app.schemas.kiosk import KioskManualAttendanceRequest, VisitorLogCreate
from app.services import kiosk_service

router = APIRouter(prefix="/api/kiosk", tags=["kiosk"])


@router.get("/session")
async def kiosk_session(
    response: Response,
    t: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db, t)
    response.set_cookie(
        key="fuwa_kiosk_token",
        value=kiosk.token,
        httponly=True,
        samesite="strict",
        secure=not settings.debug,
        max_age=315360000,
    )
    return success_response({"message": "Kiosk session established"})


@router.get("/recent-events")
async def recent_events(
    limit: int = Query(default=20, ge=1, le=50),
    kiosk: KioskToken = Depends(get_kiosk_context),
    db: AsyncSession = Depends(get_db),
):
    events = await kiosk_service.get_recent_events(db, kiosk, limit)
    return success_response(events)


@router.get("/employees")
async def kiosk_employees(
    q: str | None = None,
    kiosk: KioskToken = Depends(get_kiosk_context),
    db: AsyncSession = Depends(get_db),
):
    employees = await kiosk_service.list_kiosk_employees(db, kiosk, q)
    return success_response(employees)


@router.post("/visitor-log")
async def visitor_log(
    payload: VisitorLogCreate,
    kiosk: KioskToken = Depends(get_kiosk_context),
    db: AsyncSession = Depends(get_db),
):
    result = await kiosk_service.create_visitor_log(
        db, kiosk, payload.visitor_name, payload.id_number, payload.vehicle_plate, payload.purpose
    )
    return success_response(result)


@router.post("/manual-attendance")
async def manual_attendance(
    payload: KioskManualAttendanceRequest,
    kiosk: KioskToken = Depends(get_kiosk_context),
    db: AsyncSession = Depends(get_db),
):
    result = await kiosk_service.kiosk_manual_attendance(db, kiosk, payload.employee_id, payload.action)
    return success_response(result)


@router.get("/company-info")
async def company_info(
    kiosk: KioskToken = Depends(get_kiosk_context),
    db: AsyncSession = Depends(get_db),
):
    info = await kiosk_service.get_company_info(db)
    return success_response(info)
