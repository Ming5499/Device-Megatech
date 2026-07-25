import secrets
import string
import uuid
from datetime import datetime, timezone

from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.core import email_client
from app.core.security import hash_password
from app.models.department import Department
from app.models.employee import Employee
from app.models.office import Office
from app.models.shift import Shift
from app.schemas.employee import EmployeeCreate, EmployeeUpdate
from app.services import upload_service
from app.services.auth_service import revoke_all_refresh_tokens


async def list_employees(
    db: AsyncSession,
    q: str | None = None,
    dept_id: str | None = None,
    shift_id: str | None = None,
    role: str | None = None,
    is_active: bool = True,
    page: int = 1,
    per_page: int = 50,
) -> tuple[list[Employee], int]:
    stmt = select(Employee).where(Employee.is_active == is_active)
    if q:
        stmt = stmt.where(Employee.full_name.ilike(f"%{q}%"))
    if dept_id:
        stmt = stmt.where(Employee.department_id == dept_id)
    if shift_id:
        stmt = stmt.where(Employee.shift_id == shift_id)
    if role:
        stmt = stmt.where(Employee.role == role)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await db.execute(count_stmt)).scalar_one()

    stmt = stmt.order_by(Employee.full_name).offset((page - 1) * per_page).limit(per_page)
    rows = (await db.execute(stmt)).scalars().all()
    return list(rows), total


async def _ref_or_none(db: AsyncSession, model, id_) -> dict | None:
    if id_ is None:
        return None
    row = await db.get(model, id_)
    return {"id": str(row.id), "name": row.name} if row else None


async def to_employee_out(db: AsyncSession, employee: Employee) -> dict:
    return {
        "id": str(employee.id),
        "full_name": employee.full_name,
        "email": employee.email,
        "role": employee.role,
        "job_title": employee.job_title,
        "department": await _ref_or_none(db, Department, employee.department_id),
        "office": await _ref_or_none(db, Office, employee.office_id),
        "shift": await _ref_or_none(db, Shift, employee.shift_id),
        "device_user_id": employee.device_user_id,
        "photo_url": employee.photo_url,
        "allow_remote": employee.allow_remote,
        "is_active": employee.is_active,
        "attention_note": employee.attention_note,
        "attention_note_acknowledged_at": (
            employee.attention_note_acknowledged_at.isoformat() if employee.attention_note_acknowledged_at else None
        ),
        "fingerprint_enrolled_at": employee.fingerprint_enrolled_at.isoformat() if employee.fingerprint_enrolled_at else None,
        "face_enrolled_at": employee.face_enrolled_at.isoformat() if employee.face_enrolled_at else None,
    }


async def create_employee(db: AsyncSession, data: EmployeeCreate, caller_role: str) -> Employee:
    if data.role == "DIRECTOR" and caller_role == "HR":
        raise AppError(403, "FORBIDDEN", "HR không thể tạo tài khoản DIRECTOR")

    employee = Employee(
        id=uuid.uuid4(),
        full_name=data.full_name,
        email=data.email,
        password_hash=hash_password(data.password),
        role=data.role,
        job_title=data.job_title,
        department_id=data.department_id,
        office_id=data.office_id,
        shift_id=data.shift_id,
        device_user_id=data.device_user_id,
        allow_remote=data.allow_remote,
        is_active=True,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(employee)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        if "uq_employees_email" in str(exc.orig):
            raise AppError(409, "EMAIL_EXISTS", "Email đã được dùng bởi nhân viên khác")
        if "uq_employees_device_user_id" in str(exc.orig):
            raise AppError(409, "DEVICE_USER_ID_EXISTS", "device_user_id đã được gán cho nhân viên khác")
        raise
    await db.refresh(employee)
    return employee


async def get_employee_or_404(db: AsyncSession, employee_id: str) -> Employee:
    employee = await db.get(Employee, employee_id)
    if employee is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy nhân viên")
    return employee


async def update_employee(db: AsyncSession, employee_id: str, data: EmployeeUpdate, caller_role: str) -> Employee:
    employee = await get_employee_or_404(db, employee_id)

    if employee.role == "DIRECTOR" and caller_role == "HR":
        raise AppError(403, "FORBIDDEN", "HR không thể sửa tài khoản DIRECTOR")

    updates = data.model_dump(exclude_unset=True)
    if "attention_note" in updates and updates["attention_note"] != employee.attention_note:
        employee.attention_note_acknowledged_at = None
    for field, value in updates.items():
        setattr(employee, field, value)
    employee.updated_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(employee)
    return employee


async def soft_delete_employee(db: AsyncSession, employee_id: str, caller_id: str) -> None:
    if str(employee_id) == str(caller_id):
        raise AppError(400, "CANNOT_DELETE_SELF", "Không thể xóa tài khoản đang đăng nhập")

    employee = await get_employee_or_404(db, employee_id)
    employee.is_active = False
    employee.updated_at = datetime.now(timezone.utc)
    await revoke_all_refresh_tokens(db, employee.id)
    await db.commit()


def _generate_temp_password() -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(12))


async def reset_password(db: AsyncSession, employee_id: str, caller_role: str) -> tuple[str, bool]:
    employee = await get_employee_or_404(db, employee_id)

    if employee.role == "DIRECTOR" and caller_role == "HR":
        raise AppError(403, "FORBIDDEN", "HR không thể reset mật khẩu tài khoản DIRECTOR")

    temp_password = _generate_temp_password()
    employee.password_hash = hash_password(temp_password)
    employee.updated_at = datetime.now(timezone.utc)
    await revoke_all_refresh_tokens(db, employee.id)
    await db.commit()

    emailed = False
    if email_client.is_configured():
        emailed = email_client.send_email(
            employee.email,
            "Mật khẩu tạm thời - Fuwa AMS",
            f"Chào {employee.full_name},\n\n"
            "Mật khẩu đăng nhập Fuwa AMS của bạn đã được đặt lại. Mật khẩu tạm thời:\n\n"
            f"{temp_password}\n\n"
            "Vui lòng đăng nhập và đổi mật khẩu ngay để đảm bảo an toàn tài khoản.",
        )
    return temp_password, emailed


async def update_employee_photo(db: AsyncSession, employee_id: str, file: UploadFile) -> str:
    employee = await get_employee_or_404(db, employee_id)
    photo_url = await upload_service.validate_and_save_image(file, f"photos/{uuid.uuid4()}.jpg", "JPEG")
    employee.photo_url = photo_url
    employee.updated_at = datetime.now(timezone.utc)
    await db.commit()
    return photo_url
