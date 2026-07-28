from fastapi import APIRouter, BackgroundTasks, Depends, File, Query, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.deps import get_db
from app.schemas.common import success_response
from app.schemas.employee import EmployeeCreate, EmployeeUpdate, BiometricEnrollmentRequest, DeviceRemovalRequest
from app.services import device_service
from app.services import employee_import_service
from app.services import employee_service

router = APIRouter(prefix="/api/employees", tags=["employees"])


@router.get("")
async def list_employees(
    q: str | None = None,
    dept_id: str | None = None,
    shift_id: str | None = None,
    role: str | None = None,
    is_active: bool = True,
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=50, ge=1, le=200),
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    rows, total = await employee_service.list_employees(
        db, q=q, dept_id=dept_id, shift_id=shift_id, role=role, is_active=is_active, page=page, per_page=per_page
    )
    data = [await employee_service.to_employee_out(db, row) for row in rows]
    body = success_response(data)
    body["meta"] = {"total": total, "page": page, "per_page": per_page}
    return body


@router.post("")
async def create_employee(
    payload: EmployeeCreate,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    employee = await employee_service.create_employee(db, payload, current["role"])
    return success_response(await employee_service.to_employee_out(db, employee))


@router.post("/import")
async def import_employees(
    file: UploadFile = File(...),
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    result = await employee_import_service.import_employees_from_excel(db, file, current["role"])
    return success_response(result)


@router.get("/{employee_id}")
async def get_employee(
    employee_id: str,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    employee = await employee_service.get_employee_or_404(db, employee_id)
    return success_response(await employee_service.to_employee_out(db, employee))


@router.patch("/{employee_id}")
async def update_employee(
    employee_id: str,
    payload: EmployeeUpdate,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    employee = await employee_service.update_employee(db, employee_id, payload, current["role"])
    return success_response(await employee_service.to_employee_out(db, employee))


@router.delete("/{employee_id}")
async def delete_employee(
    employee_id: str,
    current: dict = Depends(require_role("DIRECTOR")),
    db: AsyncSession = Depends(get_db),
):
    await employee_service.soft_delete_employee(db, employee_id, current["id"])
    return success_response({"message": "Nhân viên đã được vô hiệu hóa"})


@router.post("/{employee_id}/reset-password")
async def reset_password(
    employee_id: str,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    temp_password, emailed = await employee_service.reset_password(db, employee_id, current["role"])
    return success_response({"temp_password": temp_password, "emailed": emailed})


@router.post("/{employee_id}/photo")
async def upload_employee_photo(
    employee_id: str,
    photo: UploadFile = File(...),
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    photo_url = await employee_service.update_employee_photo(db, employee_id, photo)
    return success_response({"photo_url": photo_url})


@router.post("/{employee_id}/enroll-biometric")
async def enroll_biometric(
    employee_id: str,
    payload: BiometricEnrollmentRequest,
    background_tasks: BackgroundTasks,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    employee = await employee_service.get_employee_or_404(db, employee_id)
    await device_service.get_device_or_404(db, payload.device_id)
    await device_service.start_biometric_enrollment(
        db, background_tasks, payload.device_id, employee, payload.biometric_type
    )
    return success_response({"message": "Đã gửi lệnh xuống thiết bị — yêu cầu nhân viên tới thiết bị để hoàn tất đăng ký vân tay"})


@router.post("/{employee_id}/remove-from-device")
async def remove_from_device(
    employee_id: str,
    payload: DeviceRemovalRequest,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    employee = await employee_service.get_employee_or_404(db, employee_id)
    await device_service.get_device_or_404(db, payload.device_id)
    await device_service.remove_user_from_device(db, payload.device_id, employee)
    return success_response({"message": "Đã xoá nhân viên khỏi thiết bị"})
