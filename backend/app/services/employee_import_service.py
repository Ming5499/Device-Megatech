import itertools
from io import BytesIO

from fastapi import UploadFile
from openpyxl import load_workbook
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.models.department import Department
from app.models.office import Office
from app.models.shift import Shift
from app.schemas.employee import EmployeeCreate
from app.services import employee_service
from app.services.employee_service import _generate_temp_password

EXPECTED_HEADERS = [
    "Họ tên", "Email", "Vai trò", "Chức danh", "Phòng ban", "Ca làm", "Cơ sở",
    "Mã nhân viên (Device ID)", "Cho phép remote",
]
MAX_ROWS = 500
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB


def _cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        # openpyxl reads numeric-formatted cells (e.g. a Device ID typed as a
        # number in Excel) as float -- without this, "1001" would round-trip
        # as the string "1001.0" and silently stop matching ZKTeco's
        # device_user_id.
        value = int(value)
    return str(value).strip()


def _format_validation_error(exc: ValidationError) -> str:
    first = exc.errors()[0]
    field = first["loc"][0] if first["loc"] else "?"
    return f"{field}: {first['msg']}"


async def import_employees_from_excel(db: AsyncSession, file: UploadFile, caller_role: str) -> dict:
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise AppError(400, "FILE_TOO_LARGE", "File quá lớn, tối đa 5MB")

    try:
        wb = load_workbook(BytesIO(content), read_only=True, data_only=True)
        ws = wb.active
        # Cap how many rows are ever materialized, regardless of how large the
        # underlying sheet actually is -- MAX_ROWS+2 (header + MAX_ROWS+1 data
        # rows) is enough to still detect "too many rows" below without
        # reading the rest of an oversized file into memory.
        rows = list(itertools.islice(ws.iter_rows(values_only=True), MAX_ROWS + 2))
    except Exception:
        raise AppError(400, "INVALID_FILE", "File không hợp lệ, chỉ nhận .xlsx")

    if not rows:
        raise AppError(400, "INVALID_TEMPLATE", "File không có dữ liệu")

    header = [_cell(h).lower() for h in rows[0]]
    expected = [h.lower() for h in EXPECTED_HEADERS]
    if header != expected:
        raise AppError(400, "INVALID_TEMPLATE", "Cột không đúng định dạng, xem hướng dẫn")

    data_rows = rows[1:]
    if len(data_rows) > MAX_ROWS:
        raise AppError(400, "TOO_MANY_ROWS", f"Tối đa {MAX_ROWS} dòng mỗi lần import")

    departments = (await db.execute(select(Department))).scalars().all()
    dept_by_name = {d.name.strip().lower(): str(d.id) for d in departments}
    shifts = (await db.execute(select(Shift))).scalars().all()
    shift_by_name = {s.name.strip().lower(): str(s.id) for s in shifts}
    offices = (await db.execute(select(Office))).scalars().all()
    office_by_name = {o.name.strip().lower(): str(o.id) for o in offices}

    created = []
    errors = []
    for idx, row in enumerate(data_rows, start=2):
        cells = list(row) + [None] * (9 - len(row)) if len(row) < 9 else list(row)
        full_name, email, role, job_title, dept_name, shift_name, office_name, device_user_id, allow_remote_raw = cells[:9]

        try:
            if not _cell(full_name):
                raise AppError(400, "MISSING_FULL_NAME", "Thiếu họ tên")

            department_id = None
            if _cell(dept_name):
                key = _cell(dept_name).lower()
                if key not in dept_by_name:
                    raise AppError(400, "DEPARTMENT_NOT_FOUND", f"Phòng ban '{_cell(dept_name)}' không tồn tại")
                department_id = dept_by_name[key]

            shift_id = None
            if _cell(shift_name):
                key = _cell(shift_name).lower()
                if key not in shift_by_name:
                    raise AppError(400, "SHIFT_NOT_FOUND", f"Ca làm '{_cell(shift_name)}' không tồn tại")
                shift_id = shift_by_name[key]

            office_id = None
            if _cell(office_name):
                key = _cell(office_name).lower()
                if key not in office_by_name:
                    raise AppError(400, "OFFICE_NOT_FOUND", f"Cơ sở '{_cell(office_name)}' không tồn tại")
                office_id = office_by_name[key]

            allow_remote = _cell(allow_remote_raw).upper() in ("CÓ", "TRUE", "1")

            payload = EmployeeCreate(
                full_name=_cell(full_name),
                email=_cell(email),
                password=_generate_temp_password(),
                role=(_cell(role).upper() or "EMPLOYEE"),
                job_title=_cell(job_title) or None,
                department_id=department_id,
                office_id=office_id,
                shift_id=shift_id,
                device_user_id=_cell(device_user_id) or None,
                allow_remote=allow_remote,
            )
        except AppError as exc:
            errors.append({"row": idx, "message": exc.message})
            continue
        except ValidationError as exc:
            errors.append({"row": idx, "message": _format_validation_error(exc)})
            continue

        try:
            employee = await employee_service.create_employee(db, payload, caller_role)
        except AppError as exc:
            errors.append({"row": idx, "message": exc.message})
            continue
        except IntegrityError:
            # create_employee already rolled back before re-raising an unrecognized
            # IntegrityError (i.e. one that isn't the email/device_user_id uniqueness
            # cases it already converts to AppError) -- the session is clean, so this
            # row can be skipped without aborting the rest of the batch.
            errors.append({"row": idx, "message": "Không thể tạo nhân viên do vi phạm ràng buộc dữ liệu"})
            continue

        created.append({
            "row": idx,
            "employee_id": str(employee.id),
            "email": employee.email,
            "temp_password": payload.password,
        })

    return {"created": created, "errors": errors}
