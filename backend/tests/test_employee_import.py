import uuid
from io import BytesIO

import pytest
from openpyxl import Workbook
from sqlalchemy import text

from app.core.security import hash_password

HEADER = [
    "Họ tên", "Email", "Vai trò", "Chức danh", "Phòng ban", "Ca làm", "Cơ sở",
    "Mã nhân viên (Device ID)", "Cho phép remote",
]


def _build_xlsx(rows: list[list]) -> bytes:
    wb = Workbook()
    ws = wb.active
    for row in rows:
        ws.append(row)
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.read()


async def _login_as(client, db_session, email, role="DIRECTOR"):
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, allow_remote, is_active) "
            "VALUES (:id, 'Test', :email, :hash, :role, false, true)"
        ),
        {"id": emp_id, "email": email, "hash": hash_password("Secret@123"), "role": role},
    )
    await db_session.commit()
    resp = await client.post("/api/auth/login", json={"email": email, "password": "Secret@123"})
    return resp.json()["data"]["access_token"]


async def _insert_department(db_session, name="IT"):
    dept_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO departments (id, name) VALUES (:id, :name)"), {"id": dept_id, "name": name}
    )
    await db_session.commit()
    return dept_id


def _upload(rows):
    return {"file": ("employees.xlsx", _build_xlsx(rows), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}


@pytest.mark.asyncio
async def test_import_creates_all_valid_rows(client, db_session):
    token = await _login_as(client, db_session, "hr-import@company.com", role="HR")
    await _insert_department(db_session, "IT")

    rows = [
        HEADER,
        ["Nguyen Van A", "import-a@company.com", "EMPLOYEE", "Dev", "IT", "", "", "", ""],
        ["Tran Thi B", "import-b@company.com", "", "", "", "", "", "", "Có"],
    ]
    response = await client.post(
        "/api/employees/import", files=_upload(rows), headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert len(data["created"]) == 2
    assert data["errors"] == []
    assert data["created"][0]["email"] == "import-a@company.com"
    assert len(data["created"][0]["temp_password"]) >= 10


@pytest.mark.asyncio
async def test_import_reports_row_error_for_duplicate_email_but_creates_others(client, db_session):
    token = await _login_as(client, db_session, "hr-import2@company.com", role="HR")
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, allow_remote, is_active) "
            "VALUES (:id, 'Existing', 'dup@company.com', 'x', 'EMPLOYEE', false, true)"
        ),
        {"id": str(uuid.uuid4())},
    )
    await db_session.commit()

    rows = [
        HEADER,
        ["Trung Duplicate", "dup@company.com", "EMPLOYEE", "", "", "", "", "", ""],
        ["Le Thi C", "import-c@company.com", "EMPLOYEE", "", "", "", "", "", ""],
    ]
    response = await client.post(
        "/api/employees/import", files=_upload(rows), headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert len(data["created"]) == 1
    assert data["created"][0]["email"] == "import-c@company.com"
    assert len(data["errors"]) == 1
    assert data["errors"][0]["row"] == 2


@pytest.mark.asyncio
async def test_import_reports_row_error_for_unknown_department(client, db_session):
    token = await _login_as(client, db_session, "hr-import3@company.com", role="HR")

    rows = [HEADER, ["Nguyen Van D", "import-d@company.com", "EMPLOYEE", "", "Phong Khong Ton Tai", "", "", "", ""]]
    response = await client.post(
        "/api/employees/import", files=_upload(rows), headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["created"] == []
    assert len(data["errors"]) == 1
    assert "Phong Khong Ton Tai" in data["errors"][0]["message"]


@pytest.mark.asyncio
async def test_import_hr_cannot_create_director_row_but_others_still_created(client, db_session):
    token = await _login_as(client, db_session, "hr-import4@company.com", role="HR")

    rows = [
        HEADER,
        ["Muon Lam Sep", "wannabe-director@company.com", "DIRECTOR", "", "", "", "", "", ""],
        ["Nhan Vien Binh Thuong", "import-e@company.com", "EMPLOYEE", "", "", "", "", "", ""],
    ]
    response = await client.post(
        "/api/employees/import", files=_upload(rows), headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert len(data["created"]) == 1
    assert data["created"][0]["email"] == "import-e@company.com"
    assert len(data["errors"]) == 1
    assert data["errors"][0]["row"] == 2


@pytest.mark.asyncio
async def test_import_rejects_non_xlsx_file(client, db_session):
    token = await _login_as(client, db_session, "hr-import5@company.com", role="HR")

    response = await client.post(
        "/api/employees/import",
        files={"file": ("notes.txt", b"just some plain text", "text/plain")},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_FILE"


@pytest.mark.asyncio
async def test_import_rejects_more_than_500_rows(client, db_session):
    token = await _login_as(client, db_session, "hr-import6@company.com", role="HR")

    rows = [HEADER] + [[f"NV {i}", f"bulk{i}@company.com", "EMPLOYEE", "", "", "", "", "", ""] for i in range(501)]
    response = await client.post(
        "/api/employees/import", files=_upload(rows), headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "TOO_MANY_ROWS"


@pytest.mark.asyncio
async def test_import_rejects_wrong_header(client, db_session):
    token = await _login_as(client, db_session, "hr-import7@company.com", role="HR")

    rows = [["Ten", "Mail"], ["Nguyen Van A", "wrong-header@company.com"]]
    response = await client.post(
        "/api/employees/import", files=_upload(rows), headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_TEMPLATE"


@pytest.mark.asyncio
async def test_import_employee_role_forbidden(client, db_session):
    token = await _login_as(client, db_session, "emp-import@company.com", role="EMPLOYEE")

    rows = [HEADER, ["Nguyen Van A", "forbidden@company.com", "EMPLOYEE", "", "", "", "", "", ""]]
    response = await client.post(
        "/api/employees/import", files=_upload(rows), headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_import_reports_row_error_for_unrecognized_integrity_error_but_creates_others(client, db_session):
    # Review finding (2026-07-24): create_employee re-raises a bare IntegrityError
    # (unwrapped) for any DB constraint violation other than the two it explicitly
    # recognizes (email/device_user_id uniqueness). "a'b@company.com" passes
    # Pydantic's EmailStr (which permits a quoted-string local part) but fails the
    # DB's own chk_employees_email_format CHECK constraint (no apostrophe allowed),
    # so it triggers exactly that unrecognized-IntegrityError path. This must be
    # caught per-row, not crash the whole import.
    token = await _login_as(client, db_session, "hr-import8@company.com", role="HR")

    rows = [
        HEADER,
        ["Ky Tu La", "a'b@company.com", "EMPLOYEE", "", "", "", "", "", ""],
        ["Nhan Vien Binh Thuong", "import-f@company.com", "EMPLOYEE", "", "", "", "", "", ""],
    ]
    response = await client.post(
        "/api/employees/import", files=_upload(rows), headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert len(data["created"]) == 1
    assert data["created"][0]["email"] == "import-f@company.com"
    assert len(data["errors"]) == 1
    assert data["errors"][0]["row"] == 2


@pytest.mark.asyncio
async def test_import_rejects_file_larger_than_5mb(client, db_session):
    # Whole-branch review finding (2026-07-24): the file was fully read and
    # parsed into memory before the 500-row cap ever ran, so an oversized
    # upload could exhaust memory regardless of what it actually contained.
    token = await _login_as(client, db_session, "hr-import9@company.com", role="HR")

    oversized_content = b"x" * (5 * 1024 * 1024 + 1)
    response = await client.post(
        "/api/employees/import",
        files={
            "file": (
                "huge.xlsx",
                oversized_content,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "FILE_TOO_LARGE"


def test_cell_coerces_whole_number_float_to_int_string():
    # Whole-branch review finding (2026-07-24): openpyxl can hand back a
    # numeric-formatted cell (e.g. a Device ID typed as a plain number) as a
    # Python float. Without coercion, str(1001.0) == "1001.0" would silently
    # stop matching ZKTeco's device_user_id (which pushes "1001").
    from app.services.employee_import_service import _cell

    assert _cell(1001.0) == "1001"


def test_cell_preserves_non_integer_float():
    from app.services.employee_import_service import _cell

    assert _cell(1001.5) == "1001.5"


def test_cell_handles_none_and_strips_whitespace():
    from app.services.employee_import_service import _cell

    assert _cell(None) == ""
    assert _cell("  Nguyen Van A  ") == "Nguyen Van A"
