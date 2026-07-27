from datetime import date, datetime

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_employee, require_role
from app.api.errors import AppError
from app.db.deps import get_db
from app.models.employee import Employee
from app.schemas.attendance import AttendanceEditRequest, AttendanceManualCreate, AttendanceReviewRequest
from app.schemas.checkin_location import RegisterLocationRequest
from app.schemas.common import success_response
from app.services import attendance_service
from app.services import checkin_location_service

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


@router.get("/calendar")
async def get_calendar(
    month: int = Query(ge=1, le=12),
    year: int = Query(ge=2000),
    dept_id: str | None = None,
    shift_id: str | None = None,
    emp_id: str | None = None,
    current: dict = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
):
    if current["role"] in ("DIRECTOR", "HR"):
        effective_dept_id, effective_shift_id, effective_emp_id = dept_id, shift_id, emp_id
    else:
        effective_dept_id, effective_shift_id, effective_emp_id = None, None, current["id"]
    result = await attendance_service.get_calendar(db, month, year, effective_dept_id, effective_shift_id, effective_emp_id)
    return {"success": True, "data": result}


@router.get("/{record_id}")
async def get_detail(
    record_id: str,
    current: dict = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
):
    detail = await attendance_service.get_attendance_detail(db, record_id, current["role"], current["id"])
    return success_response(detail)


@router.patch("/{record_id}")
async def patch_record(
    record_id: str,
    payload: AttendanceEditRequest,
    request: Request,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    record = await attendance_service.update_attendance_record(
        db, record_id, payload.check_in_time, payload.check_out_time, payload.note, current["id"], request
    )
    return success_response({"id": str(record.id), "status": record.status, "note": record.note})


@router.patch("/{record_id}/review")
async def review_record(
    record_id: str,
    payload: AttendanceReviewRequest,
    request: Request,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    record = await attendance_service.set_review_status(db, record_id, payload.review_status, current["id"], request)
    return success_response({"id": str(record.id), "review_status": record.review_status})


@router.post("/manual")
async def post_manual(
    payload: AttendanceManualCreate,
    request: Request,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    record = await attendance_service.create_manual_attendance(
        db,
        payload.employee_id,
        payload.shift_id,
        payload.date,
        payload.check_in_time,
        payload.check_out_time,
        payload.note,
        current["id"],
        request,
    )
    return success_response({"id": str(record.id), "status": record.status, "type": record.type})


@router.post("/remote-checkin")
async def post_remote_checkin(
    latitude: float = Form(...),
    longitude: float = Form(...),
    accuracy: float | None = Form(default=None),
    photo: UploadFile = File(...),
    current: dict = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
):
    result = await attendance_service.remote_checkin(
        db, current["id"], latitude, longitude, accuracy, photo
    )
    return success_response(result)


@router.post("/register-location")
async def register_location(
    payload: RegisterLocationRequest,
    current: dict = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
):
    employee = await db.get(Employee, current["id"])
    if employee is None or not employee.allow_remote:
        raise AppError(403, "REMOTE_NOT_ALLOWED", "Tài khoản này không được phép chấm công remote")
    location = await checkin_location_service.register_location_by_employee(
        db, current["id"], payload.name, payload.address, payload.latitude, payload.longitude
    )
    return success_response(checkin_location_service.to_location_out(location))
