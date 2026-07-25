# DEV-09 Biometric Enrollment Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let HR/Director trigger fingerprint/face enrollment for an employee at a specific ZKTeco device from the web console, using the command-queue infrastructure that already works in production (`sync_device_time`/`sync_user_to_device`), and record enrollment completion when the device reports it back — without ever storing the raw biometric template.

**Architecture:** Backend adds one new command-builder function (`start_biometric_enrollment`) that reuses the existing `enqueue_command`/`device_commands` pipeline, a new `POST /api/employees/{id}/enroll-biometric` route, and a new branch in the existing ADMS webhook (`receive_attlog`) that recognizes `table=FP`/`table=FACE` pushes and stamps a per-employee `*_enrolled_at` timestamp — trusting only the first tab-separated field (PIN) from each pushed line, nothing else. Frontend adds a modal (device + biometric-type picker) reachable from the Employees table, plus a status column.

**Tech Stack:** FastAPI/SQLAlchemy/Alembic (backend, no new deps), React (frontend, no new deps).

## Global Constraints

- **Không lưu dữ liệu sinh trắc học thô** (template vân tay/khuôn mặt) ở bất kỳ đâu trong hệ thống — chỉ ghi nhận thời điểm hoàn tất (`fingerprint_enrolled_at`/`face_enrolled_at`). Máy chấm công là nơi lưu trữ/đối chiếu duy nhất.
- **Cú pháp lệnh `STARTENROLL PIN=<pin>&BACKUPNUM=<n>` và định dạng dữ liệu `table=FP`/`table=FACE` máy đẩy về CHƯA được validate trên phần cứng thật** (không có quyền truy cập máy SenseFace 4A thật trong phiên brainstorm/lập kế hoạch này). Vì vậy: (1) `BIOMETRIC_BACKUPNUM` phải là 1 hằng số tách riêng, dễ sửa 1 dòng; (2) parser cho `table=FP`/`FACE` chỉ được tin cậy field đầu tiên (PIN) của mỗi dòng, bỏ qua toàn bộ phần còn lại — không giả định cấu trúc cụ thể nào khác; (3) Task 3 phải ghi 1 dòng vào `docs/decisions.md` nêu rõ rủi ro này là gap cần validate trước khi go-live production.
- Trường `attention_note` (từ sub-project KIOSK-03 vừa merge) đã có sẵn trên `Employee`/`to_employee_out` — không đụng tới, chỉ thêm field mới cạnh nó.
- Route mới yêu cầu role `DIRECTOR`/`HR` (khớp mọi route khác trong `api/employees.py`).
- Nhân viên phải có `device_user_id` (PIN) mới gửi lệnh được — validate ở tầng service (`device_service.py`), không phải ở route, khớp quy ước hiện có của codebase (route mỏng, service raise `AppError`).
- Backend venv: `cd backend && .venv312/Scripts/python.exe -m pytest ...`. Migration áp dụng cả 2 DB (`fuwa_db` và `fuwa_db_test`, dùng `DATABASE_URL` override cho DB thứ 2 — xem Task 1).
- Mọi hàm test `async def` phải có `@pytest.mark.asyncio` (pytest-asyncio `Mode.STRICT` — thiếu decorator sẽ bị skip âm thầm, không fail).
- Commit một lần sau mỗi task, sau khi test pass.

---

### Task 1: Schema — `employees.fingerprint_enrolled_at` + `face_enrolled_at`

**Files:**
- Create: `backend/migrations/versions/0006_biometric_enrollment.py`
- Modify: `backend/app/models/employee.py`
- Modify: `docs/fuwa_ams_erd.sql`
- Test: `backend/tests/test_biometric_enrollment_migration.py`

**Interfaces:**
- Produces: `Employee.fingerprint_enrolled_at: datetime | None`, `Employee.face_enrolled_at: datetime | None` — Tasks 2 and 3 reference these two attribute names exactly.

- [ ] **Step 1: Write the failing schema test**

Create `backend/tests/test_biometric_enrollment_migration.py`:

```python
import pytest
from sqlalchemy import text


@pytest.mark.asyncio
async def test_employees_table_has_biometric_enrollment_columns(db_session):
    result = await db_session.execute(
        text("SELECT column_name, is_nullable FROM information_schema.columns WHERE table_name = 'employees' "
             "AND column_name IN ('fingerprint_enrolled_at', 'face_enrolled_at')")
    )
    rows = {row[0]: row[1] for row in result.all()}
    assert rows == {"fingerprint_enrolled_at": "YES", "face_enrolled_at": "YES"}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_biometric_enrollment_migration.py -v`
Expected: FAIL — `rows` is `{}` (columns don't exist yet).

- [ ] **Step 3: Write the migration**

Create `backend/migrations/versions/0006_biometric_enrollment.py`:

```python
"""employees.fingerprint_enrolled_at + face_enrolled_at (DEV-09)

Revision ID: 0006
Revises: 0005
Create Date: 2026-07-25

"""
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE employees
            ADD COLUMN fingerprint_enrolled_at TIMESTAMPTZ,
            ADD COLUMN face_enrolled_at        TIMESTAMPTZ
    """)
    op.execute("""
        COMMENT ON COLUMN employees.fingerprint_enrolled_at IS
        'Thời điểm NV hoàn tất đăng ký vân tay tại thiết bị gần nhất (DEV-09, thêm 2026-07-25, xem docs/decisions.md). NULL = chưa đăng ký. Không lưu template vân tay -- máy chấm công là nơi lưu trữ/đối chiếu duy nhất.'
    """)
    op.execute("""
        COMMENT ON COLUMN employees.face_enrolled_at IS
        'Thời điểm NV hoàn tất đăng ký khuôn mặt tại thiết bị gần nhất (DEV-09, thêm 2026-07-25, xem docs/decisions.md). NULL = chưa đăng ký. Không lưu template khuôn mặt.'
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE employees DROP COLUMN IF EXISTS face_enrolled_at")
    op.execute("ALTER TABLE employees DROP COLUMN IF EXISTS fingerprint_enrolled_at")
```

- [ ] **Step 4: Apply the migration to both databases**

Run: `cd backend && .venv312/Scripts/python.exe -m alembic upgrade head` (applies to `fuwa_db`)
Then, using the `TEST_DATABASE_URL` value from `backend/.env`: `cd backend && DATABASE_URL=<value of TEST_DATABASE_URL from backend/.env> .venv312/Scripts/python.exe -m alembic upgrade head` (applies to `fuwa_db_test`).

- [ ] **Step 5: Run test to verify it passes**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_biometric_enrollment_migration.py -v`
Expected: PASS.

- [ ] **Step 6: Add the two fields to the `Employee` model**

In `backend/app/models/employee.py`, add these two lines to the `Employee` class, after the `attention_note_acknowledged_at` line added by the prior KIOSK-03 work:

```python
    fingerprint_enrolled_at = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    face_enrolled_at = mapped_column(TIMESTAMP(timezone=True), nullable=True)
```

(`TIMESTAMP` is already imported in this file from `sqlalchemy.dialects.postgresql` — used by `last_login_at`/`created_at`/`attention_note_acknowledged_at`, no import change needed.)

- [ ] **Step 7: Update the ERD reference doc**

In `docs/fuwa_ams_erd.sql`, find the `employees` table definition. Add the two new columns right after the `attention_note_acknowledged_at` line added by KIOSK-03:

```sql
    fingerprint_enrolled_at        TIMESTAMPTZ,
    face_enrolled_at               TIMESTAMPTZ,
```

Add two `COMMENT ON COLUMN` lines near the existing `attention_note`/`attention_note_acknowledged_at` comments:

```sql
COMMENT ON COLUMN employees.fingerprint_enrolled_at IS 'Thời điểm NV hoàn tất đăng ký vân tay tại thiết bị gần nhất (DEV-09, thêm 2026-07-25, xem docs/decisions.md). NULL = chưa đăng ký. Không lưu template vân tay -- máy chấm công là nơi lưu trữ/đối chiếu duy nhất.';
COMMENT ON COLUMN employees.face_enrolled_at IS 'Thời điểm NV hoàn tất đăng ký khuôn mặt tại thiết bị gần nhất (DEV-09, thêm 2026-07-25, xem docs/decisions.md). NULL = chưa đăng ký. Không lưu template khuôn mặt.';
```

- [ ] **Step 8: Run the full backend suite to confirm no regressions**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest --deselect tests/test_e2e_smoke.py::test_attlog_push_processed_by_real_worker_creates_attendance_record -q`
Expected: all PASS.

- [ ] **Step 9: Commit**

```bash
git add backend/migrations/versions/0006_biometric_enrollment.py backend/app/models/employee.py backend/tests/test_biometric_enrollment_migration.py docs/fuwa_ams_erd.sql
git commit -m "feat: add employees.fingerprint_enrolled_at + face_enrolled_at columns (DEV-09)"
```

---

### Task 2: Backend — trigger enrollment via `POST /api/employees/{id}/enroll-biometric`

**Files:**
- Modify: `backend/app/services/device_service.py`
- Modify: `backend/app/schemas/employee.py`
- Modify: `backend/app/api/employees.py`
- Modify: `backend/app/services/employee_service.py`
- Test: `backend/tests/test_employees.py`

**Interfaces:**
- Consumes: `Employee.fingerprint_enrolled_at`/`face_enrolled_at` (Task 1), `enqueue_command(db, device_id, command_text)` and `get_device_or_404(db, device_id)` (both already exist in `device_service.py`, unchanged).
- Produces: `device_service.start_biometric_enrollment(db, device_id, employee, biometric_type) -> DeviceCommand`. `to_employee_out(db, employee)` return dict gains two keys: `"fingerprint_enrolled_at": str | None`, `"face_enrolled_at": str | None` (ISO datetime string or `None`) — Task 4 (frontend) reads exactly these two key names.

- [ ] **Step 1: Write the failing tests**

Add to `backend/tests/test_employees.py`, after the existing `test_update_employee_changing_note_value_resets_acknowledged_at` test (the last of the KIOSK-03 tests added earlier):

```python
@pytest.mark.asyncio
async def test_enroll_biometric_queues_command_for_fingerprint(client, db_session):
    token = await _login_as(client, db_session, "hr-enroll1@company.com")
    emp_id = await _insert_employee(db_session, "target-enroll1@company.com")
    await db_session.execute(text("UPDATE employees SET device_user_id = '1001' WHERE id = :id"), {"id": emp_id})
    device_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO devices (id, name, serial_number, device_token, port, last_attlog_stamp, is_active) "
             "VALUES (:id, 'Test Device', 'ENRDEV001', 'tok', 4370, 0, true)"),
        {"id": device_id},
    )
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{emp_id}/enroll-biometric",
        json={"device_id": device_id, "biometric_type": "fingerprint"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert "message" in response.json()["data"]
    result = await db_session.execute(
        text("SELECT command_text FROM device_commands WHERE device_id = :id"), {"id": device_id}
    )
    assert result.scalar_one() == "STARTENROLL PIN=1001&BACKUPNUM=1"


@pytest.mark.asyncio
async def test_enroll_biometric_queues_command_for_face(client, db_session):
    token = await _login_as(client, db_session, "hr-enroll2@company.com")
    emp_id = await _insert_employee(db_session, "target-enroll2@company.com")
    await db_session.execute(text("UPDATE employees SET device_user_id = '1002' WHERE id = :id"), {"id": emp_id})
    device_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO devices (id, name, serial_number, device_token, port, last_attlog_stamp, is_active) "
             "VALUES (:id, 'Test Device', 'ENRDEV002', 'tok', 4370, 0, true)"),
        {"id": device_id},
    )
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{emp_id}/enroll-biometric",
        json={"device_id": device_id, "biometric_type": "face"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    result = await db_session.execute(
        text("SELECT command_text FROM device_commands WHERE device_id = :id"), {"id": device_id}
    )
    assert result.scalar_one() == "STARTENROLL PIN=1002&BACKUPNUM=50"


@pytest.mark.asyncio
async def test_enroll_biometric_rejects_employee_without_device_user_id(client, db_session):
    token = await _login_as(client, db_session, "hr-enroll3@company.com")
    emp_id = await _insert_employee(db_session, "target-enroll3@company.com")
    device_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO devices (id, name, serial_number, device_token, port, last_attlog_stamp, is_active) "
             "VALUES (:id, 'Test Device', 'ENRDEV003', 'tok', 4370, 0, true)"),
        {"id": device_id},
    )
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{emp_id}/enroll-biometric",
        json={"device_id": device_id, "biometric_type": "fingerprint"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "NO_DEVICE_USER_ID"


@pytest.mark.asyncio
async def test_enroll_biometric_rejects_unknown_device(client, db_session):
    token = await _login_as(client, db_session, "hr-enroll4@company.com")
    emp_id = await _insert_employee(db_session, "target-enroll4@company.com")
    await db_session.execute(text("UPDATE employees SET device_user_id = '1004' WHERE id = :id"), {"id": emp_id})
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{emp_id}/enroll-biometric",
        json={"device_id": str(uuid.uuid4()), "biometric_type": "fingerprint"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_employee_includes_biometric_enrollment_fields(client, db_session):
    token = await _login_as(client, db_session, "hr-enroll5@company.com")
    emp_id = await _insert_employee(db_session, "target-enroll5@company.com")
    await db_session.commit()

    response = await client.get(f"/api/employees/{emp_id}", headers={"Authorization": f"Bearer {token}"})

    data = response.json()["data"]
    assert data["fingerprint_enrolled_at"] is None
    assert data["face_enrolled_at"] is None
```

Check `backend/tests/test_employees.py` already imports `uuid` and `text` at the top of the file (it does — used by `_insert_employee` and other existing tests) — no new imports needed.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_employees.py -v -k enroll_biometric or biometric_enrollment`
Expected: FAIL — `404 Not Found` on the new route (doesn't exist yet), `KeyError` on the two new `to_employee_out` fields.

- [ ] **Step 3: Add `BiometricEnrollmentRequest` schema**

In `backend/app/schemas/employee.py`, add after `EmployeeUpdate`:

```python
class BiometricEnrollmentRequest(BaseModel):
    device_id: str
    biometric_type: Literal["fingerprint", "face"]
```

(`Literal` is already imported at the top of this file.)

- [ ] **Step 4: Add `start_biometric_enrollment` to `device_service.py`**

In `backend/app/services/device_service.py`, add near `sync_user_to_device` (after it):

```python
BIOMETRIC_BACKUPNUM = {"fingerprint": 1, "face": 50}


async def start_biometric_enrollment(db: AsyncSession, device_id: str, employee: Employee, biometric_type: str) -> DeviceCommand:
    if not employee.device_user_id:
        raise AppError(400, "NO_DEVICE_USER_ID", "Nhân viên chưa có Mã nhân viên (Device User ID)")
    backupnum = BIOMETRIC_BACKUPNUM[biometric_type]
    command_text = f"STARTENROLL PIN={employee.device_user_id}&BACKUPNUM={backupnum}"
    cmd = await enqueue_command(db, device_id, command_text)
    await db.commit()
    return cmd
```

(`AppError`, `Employee`, `DeviceCommand`, `enqueue_command` are all already imported/defined in this file — no new imports needed. `BIOMETRIC_BACKUPNUM` is a module-level constant so a future on-hardware correction is a one-line change.)

- [ ] **Step 5: Add the `to_employee_out` fields**

In `backend/app/services/employee_service.py`, add two keys to `to_employee_out`'s returned dict, after the `attention_note_acknowledged_at` key added by KIOSK-03:

```python
        "fingerprint_enrolled_at": employee.fingerprint_enrolled_at.isoformat() if employee.fingerprint_enrolled_at else None,
        "face_enrolled_at": employee.face_enrolled_at.isoformat() if employee.face_enrolled_at else None,
```

- [ ] **Step 6: Add the route**

In `backend/app/api/employees.py`, add to the imports:

```python
from app.schemas.employee import EmployeeCreate, EmployeeUpdate, BiometricEnrollmentRequest
from app.services import device_service
```

Add the route at the end of the file:

```python
@router.post("/{employee_id}/enroll-biometric")
async def enroll_biometric(
    employee_id: str,
    payload: BiometricEnrollmentRequest,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    employee = await employee_service.get_employee_or_404(db, employee_id)
    await device_service.get_device_or_404(db, payload.device_id)
    await device_service.start_biometric_enrollment(db, payload.device_id, employee, payload.biometric_type)
    return success_response({"message": "Đã gửi lệnh — yêu cầu nhân viên tới thiết bị để hoàn tất đăng ký"})
```

- [ ] **Step 7: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_employees.py -v`
Expected: all PASS (5 new + every pre-existing test in this file — no regressions).

- [ ] **Step 8: Commit**

```bash
git add backend/app/services/device_service.py backend/app/schemas/employee.py backend/app/api/employees.py backend/app/services/employee_service.py backend/tests/test_employees.py
git commit -m "feat: let HR/Director trigger biometric enrollment for an employee at a device (DEV-09)"
```

---

### Task 3: Backend — receive enrollment result at the ADMS webhook

**Files:**
- Modify: `backend/app/api/webhook.py`
- Modify: `docs/decisions.md`
- Test: `backend/tests/test_webhook.py`

**Interfaces:**
- Consumes: `Employee.fingerprint_enrolled_at`/`face_enrolled_at` (Task 1).
- Produces: no new function other tasks depend on — this task closes the loop (device → server) independently of Task 2 (web → device).

- [ ] **Step 1: Write the failing tests**

Add to `backend/tests/test_webhook.py`, after the existing `_insert_device` helper function, a matching employee helper:

```python
async def _insert_employee(db_session, device_user_id, email="enrolltest@company.com"):
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, device_user_id, allow_remote, is_active) "
            "VALUES (:id, 'Enroll Test', :email, 'x', 'EMPLOYEE', :duid, false, true)"
        ),
        {"id": emp_id, "email": email, "duid": device_user_id},
    )
    await db_session.commit()
    return emp_id
```

Add these tests after the existing `test_attlog_push_unknown_device_returns_error` test:

```python
@pytest.mark.asyncio
async def test_fp_push_sets_fingerprint_enrolled_at(client, db_session):
    await _insert_device(db_session, serial="FPDEV001")
    emp_id = await _insert_employee(db_session, "2001")

    response = await client.post(
        "/iclock/cdata", params={"SN": "FPDEV001", "table": "FP"}, content=b"2001\t6\t498\t1\tSOMETEMPLATEDATA\n"
    )

    assert response.status_code == 200
    result = await db_session.execute(
        text("SELECT fingerprint_enrolled_at, face_enrolled_at FROM employees WHERE id = :id"), {"id": emp_id}
    )
    row = result.one()
    assert row.fingerprint_enrolled_at is not None
    assert row.face_enrolled_at is None


@pytest.mark.asyncio
async def test_face_push_sets_face_enrolled_at(client, db_session):
    await _insert_device(db_session, serial="FACEDEV001")
    emp_id = await _insert_employee(db_session, "2002")

    response = await client.post(
        "/iclock/cdata", params={"SN": "FACEDEV001", "table": "FACE"}, content=b"2002\t50\t1024\tSOMEFACEDATA\n"
    )

    assert response.status_code == 200
    result = await db_session.execute(
        text("SELECT fingerprint_enrolled_at, face_enrolled_at FROM employees WHERE id = :id"), {"id": emp_id}
    )
    row = result.one()
    assert row.fingerprint_enrolled_at is None
    assert row.face_enrolled_at is not None


@pytest.mark.asyncio
async def test_fp_push_ignores_unknown_pin(client, db_session):
    await _insert_device(db_session, serial="FPDEV002")

    response = await client.post(
        "/iclock/cdata", params={"SN": "FPDEV002", "table": "FP"}, content=b"9999\t6\t498\t1\tDATA\n"
    )

    assert response.status_code == 200
    assert response.text.strip() == "OK: 0"


@pytest.mark.asyncio
async def test_fp_push_handles_multiple_lines(client, db_session):
    await _insert_device(db_session, serial="FPDEV003")
    emp1_id = await _insert_employee(db_session, "3001", email="multi1@company.com")
    emp2_id = await _insert_employee(db_session, "3002", email="multi2@company.com")

    response = await client.post(
        "/iclock/cdata", params={"SN": "FPDEV003", "table": "FP"},
        content=b"3001\t6\t498\t1\tDATA1\n3002\t6\t498\t1\tDATA2\n",
    )

    assert response.text.strip() == "OK: 2"
    result = await db_session.execute(
        text("SELECT id FROM employees WHERE fingerprint_enrolled_at IS NOT NULL AND id IN (:e1, :e2)"),
        {"e1": emp1_id, "e2": emp2_id},
    )
    assert {row.id for row in result.all()} == {uuid.UUID(emp1_id), uuid.UUID(emp2_id)}


@pytest.mark.asyncio
async def test_handshake_transflag_includes_enrollment_flags(client, db_session):
    await _insert_device(db_session, serial="TFDEV001")

    response = await client.get("/iclock/cdata", params={"SN": "TFDEV001"})

    assert "TransFlag=TransData AttLog EnrollFP FACE" in response.text
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_webhook.py -v -k "fp_push or face_push or transflag"`
Expected: FAIL — `table=FP`/`FACE` currently falls through to the ATTLOG parser (produces 0 `device_events`, doesn't touch `employees`, response text won't match `OK: N` in the way the tests expect); the TransFlag test fails because the handshake string doesn't include `EnrollFP FACE` yet.

- [ ] **Step 3: Update the handshake `TransFlag`**

In `backend/app/api/webhook.py`, change the `TransFlag` line inside `device_handshake`:

```python
        f"TransFlag=TransData AttLog EnrollFP FACE\n"
```

- [ ] **Step 4: Add the `Employee` import**

In `backend/app/api/webhook.py`, add to the imports:

```python
from app.models.employee import Employee
```

- [ ] **Step 5: Add the biometric-push handler and wire it into `receive_attlog`**

In `backend/app/api/webhook.py`, add this new function after `_get_device_by_serial`:

```python
async def _handle_biometric_enrollment_push(db: AsyncSession, device: Device, table: str, body: str) -> PlainTextResponse:
    """Máy đẩy về khi 1 NV hoàn tất đăng ký vân tay/khuôn mặt tại máy.

    Định dạng dòng chưa verify trên phần cứng thật (xem docs/decisions.md) --
    chỉ tin cậy field đầu tiên (PIN) để giảm rủi ro parse sai nếu định dạng
    thực tế khác quy ước tài liệu đã tham khảo. Không lưu phần dữ liệu
    template còn lại trong dòng.
    """
    field = "fingerprint_enrolled_at" if table == "FP" else "face_enrolled_at"
    now = datetime.now(timezone.utc)
    updated = 0
    for line in body.strip().split("\n"):
        line = line.strip()
        if not line:
            continue
        pin = line.split("\t")[0].strip()
        if not pin:
            continue
        result = await db.execute(
            select(Employee).where(Employee.device_user_id == pin, Employee.is_active == True)  # noqa: E712
        )
        employee = result.scalar_one_or_none()
        if employee is not None:
            setattr(employee, field, now)
            updated += 1

    device.last_online_at = now
    await db.commit()
    return PlainTextResponse(f"OK: {updated}")
```

In `receive_attlog`, move the `body = ...` line up so it's available before the new branch, and add the branch immediately after it (the function currently reads `body` further down, right before the `lines = body.strip().split("\n")` line — replace that section):

```python
    body = (await request.body()).decode("utf-8", errors="replace")

    if table in ("FP", "FACE"):
        return await _handle_biometric_enrollment_push(db, device, table, body)

    lines = body.strip().split("\n")
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_webhook.py -v`
Expected: all PASS (5 new + every pre-existing test in this file, including the ATTLOG tests — confirms the new branch doesn't disturb the existing ATTLOG code path).

- [ ] **Step 7: Log the unverified-hardware risk in `docs/decisions.md`**

Append to `docs/decisions.md` (following the file's existing `[YYYY-MM-DD] [module] Gap: ... → Decision: ...` format, as one unbroken paragraph like every other entry):

```
[2026-07-25] [backend, devices] Gap: DEV-09 (đăng ký vân tay/khuôn mặt từ web) cần gửi lệnh `STARTENROLL PIN=<pin>&BACKUPNUM=<n>` xuống thiết bị ZKTeco và nhận lại dữ liệu khi NV hoàn tất đăng ký (`table=FP`/`table=FACE` trong `POST /iclock/cdata`). Không có quyền truy cập máy SenseFace 4A thật trong suốt quá trình brainstorm/lập kế hoạch/code sub-project này (tham khảo `docs/zkteco/zkteco_attendance/`, một tích hợp Odoo↔ZKTeco đã chạy thật của người dùng, xác nhận model máy đúng SenseFace 4A nhưng kênh lệnh `GET /iclock/getrequest`/`POST /iclock/devicecmd` bên đó cũng chỉ là stub trả "OK", chưa từng gửi lệnh thật -- không có tham chiếu nào validate được cú pháp `STARTENROLL` hay định dạng `table=FP`/`FACE`). → Decision: triển khai theo quy ước ADMS phổ biến trong tài liệu cộng đồng (`BACKUPNUM=1` cho vân tay, `BACKUPNUM=50` cho khuôn mặt, tách thành hằng số `BIOMETRIC_BACKUPNUM` trong `device_service.py` để sửa 1 dòng nếu sai), và parser nhận kết quả (`_handle_biometric_enrollment_push` trong `webhook.py`) chỉ tin cậy field đầu tiên (PIN) của mỗi dòng dữ liệu máy đẩy về, bỏ qua toàn bộ phần còn lại -- giảm thiểu rủi ro nếu định dạng thực tế khác quy ước đã tham khảo. **Bắt buộc phải test trên máy SenseFace 4A thật trước khi coi tính năng này là production-ready** -- nếu cú pháp lệnh hoặc định dạng push thực tế khác, chỉ cần sửa `BIOMETRIC_BACKUPNUM`/command_text template và tên `table` được nhận diện, không cần thiết kế lại luồng.
```

- [ ] **Step 8: Commit**

```bash
git add backend/app/api/webhook.py backend/tests/test_webhook.py docs/decisions.md
git commit -m "feat: receive biometric enrollment results from device (DEV-09)"
```

---

### Task 4: Frontend — `Employees.jsx` enrollment modal + status column

**Files:**
- Modify: `frontend/src/api/employees.js`
- Modify: `frontend/src/pages/Employees.jsx`
- Test: `frontend/src/pages/Employees.test.jsx`

**Interfaces:**
- Consumes: `POST /api/employees/{id}/enroll-biometric` (Task 2, body `{device_id, biometric_type}`, response `{message}`), `fingerprint_enrolled_at`/`face_enrolled_at` on `GET /api/employees` list items (Task 2's `to_employee_out` shape), `useDevices()` (`frontend/src/hooks/useDevices.js`, already exists — returns `{ devices, loading, error, refetch }`, each device `{id, name, office: {id, name} | null, ...}`).

- [ ] **Step 1: Add the API client function**

In `frontend/src/api/employees.js`, add:

```jsx
export async function enrollBiometric(id, payload) {
  const { data } = await api.post(`/api/employees/${id}/enroll-biometric`, payload);
  return data.data;
}
```

- [ ] **Step 2: Write the failing tests**

Add to `frontend/src/pages/Employees.test.jsx`, after the existing `it('does not show a pending badge once the attention_note has been acknowledged', ...)` test:

```jsx
  it('opens the enrollment modal, submits, and shows the confirmation message', async () => {
    getDevices.mockResolvedValue([{ id: 'dev1', name: 'May Cong Chinh', office: null }]);
    enrollBiometric.mockResolvedValue({ message: 'Đã gửi lệnh — yêu cầu nhân viên tới thiết bị để hoàn tất đăng ký' });
    getEmployees.mockResolvedValue({
      employees: [
        {
          id: 'e1', full_name: 'Nguyen Van A', email: 'a@b.com', role: 'EMPLOYEE', job_title: 'Dev',
          department: { id: 'd1', name: 'IT' }, office: null, shift: { id: 's1', name: 'Ca sáng' },
          device_user_id: '1001', allow_remote: false, is_active: true,
          fingerprint_enrolled_at: null, face_enrolled_at: null,
        },
      ],
      meta: { total: 1, page: 1, per_page: 50 },
    });
    render(<Employees />);
    await screen.findByText('Nguyen Van A');

    fireEvent.click(screen.getByRole('button', { name: 'Đăng ký sinh trắc học' }));
    fireEvent.change(screen.getByLabelText('Thiết bị'), { target: { value: 'dev1' } });
    fireEvent.click(screen.getByRole('button', { name: 'Gửi lệnh' }));

    await waitFor(() => {
      expect(enrollBiometric).toHaveBeenCalledWith('e1', { device_id: 'dev1', biometric_type: 'fingerprint' });
    });
    expect(await screen.findByText('Đã gửi lệnh — yêu cầu nhân viên tới thiết bị để hoàn tất đăng ký')).toBeInTheDocument();
  });

  it('does not show the enroll button for an employee with no device_user_id', async () => {
    getDevices.mockResolvedValue([]);
    getEmployees.mockResolvedValue({
      employees: [
        {
          id: 'e2', full_name: 'Tran Thi C', email: 'c@b.com', role: 'EMPLOYEE', job_title: 'Dev',
          department: null, office: null, shift: null,
          device_user_id: null, allow_remote: false, is_active: true,
          fingerprint_enrolled_at: null, face_enrolled_at: null,
        },
      ],
      meta: { total: 1, page: 1, per_page: 50 },
    });
    render(<Employees />);
    await screen.findByText('Tran Thi C');
    expect(screen.queryByRole('button', { name: 'Đăng ký sinh trắc học' })).not.toBeInTheDocument();
  });

  it('shows enrolled badges only for biometric types the employee has completed', async () => {
    getDevices.mockResolvedValue([]);
    getEmployees.mockResolvedValue({
      employees: [
        {
          id: 'e3', full_name: 'Le Van D', email: 'd@b.com', role: 'EMPLOYEE', job_title: 'Dev',
          department: null, office: null, shift: null,
          device_user_id: '1003', allow_remote: false, is_active: true,
          fingerprint_enrolled_at: '2026-07-25T02:00:00+00:00', face_enrolled_at: null,
        },
      ],
      meta: { total: 1, page: 1, per_page: 50 },
    });
    render(<Employees />);
    await screen.findByText('Le Van D');
    expect(screen.getByText('Vân tay ✓')).toBeInTheDocument();
    expect(screen.queryByText('Khuôn mặt ✓')).not.toBeInTheDocument();
  });
```

Add `getDevices` and `enrollBiometric` to the mocked/imported modules at the top of the file. Change:

```jsx
vi.mock('../api/employees', () => ({
  getEmployees: vi.fn(),
  createEmployee: vi.fn(),
  updateEmployee: vi.fn(),
  deleteEmployee: vi.fn(),
  resetEmployeePassword: vi.fn(),
  uploadEmployeePhoto: vi.fn(),
  importEmployees: vi.fn(),
}));
```

to:

```jsx
vi.mock('../api/employees', () => ({
  getEmployees: vi.fn(),
  createEmployee: vi.fn(),
  updateEmployee: vi.fn(),
  deleteEmployee: vi.fn(),
  resetEmployeePassword: vi.fn(),
  uploadEmployeePhoto: vi.fn(),
  importEmployees: vi.fn(),
  enrollBiometric: vi.fn(),
}));
vi.mock('../api/devices', () => ({ getDevices: vi.fn() }));
```

Change:

```jsx
import { getEmployees, createEmployee, updateEmployee, uploadEmployeePhoto, importEmployees } from '../api/employees';
```

to:

```jsx
import { getEmployees, createEmployee, updateEmployee, uploadEmployeePhoto, importEmployees, enrollBiometric } from '../api/employees';
import { getDevices } from '../api/devices';
```

Add `getDevices.mockResolvedValue([]);` to the existing `beforeEach` block (right after the existing `getOffices.mockResolvedValue([]);` line) so every pre-existing test in this file still has a resolved (empty) device list — otherwise `useDevices()` would hang on an unresolved mock and could make unrelated tests flaky.

- [ ] **Step 3: Run tests to verify they fail**

Run: `cd frontend && npm test -- --run Employees`
Expected: FAIL — no button named "Đăng ký sinh trắc học" exists yet; the two other new tests fail for the same reason.

- [ ] **Step 4: Add state, handlers, and the modal**

In `frontend/src/pages/Employees.jsx`, add to the imports:

```jsx
import { createEmployee, updateEmployee, deleteEmployee, resetEmployeePassword, uploadEmployeePhoto, importEmployees, enrollBiometric } from '../api/employees';
import { useDevices } from '../hooks/useDevices';
```

(replaces the existing `import { createEmployee, ... } from '../api/employees';` line — same set of names plus `enrollBiometric`.)

Add `const { devices } = useDevices();` alongside the other hooks (after `const { offices } = useOffices();`).

Add state alongside the other `useState` declarations (after `const [profileLoading, setProfileLoading] = useState(false);`):

```jsx
  const [enrollEmp, setEnrollEmp] = useState(null);
  const [enrollType, setEnrollType] = useState('fingerprint');
  const [enrollDeviceId, setEnrollDeviceId] = useState('');
  const [enrollError, setEnrollError] = useState('');
  const [enrollMessage, setEnrollMessage] = useState('');
```

Add handlers (alongside `openProfile`/`closeProfile`):

```jsx
  function openEnroll(emp) {
    setEnrollEmp(emp);
    setEnrollType('fingerprint');
    setEnrollDeviceId('');
    setEnrollError('');
    setEnrollMessage('');
  }

  function closeEnroll() {
    setEnrollEmp(null);
  }

  async function submitEnroll() {
    setEnrollError('');
    try {
      const result = await enrollBiometric(enrollEmp.id, { device_id: enrollDeviceId, biometric_type: enrollType });
      setEnrollMessage(result.message);
    } catch (err) {
      setEnrollError(err.response?.data?.error?.message || 'Không gửi được lệnh đăng ký');
    }
  }
```

Add a new column to the `<Table columns={[...]}>` array, right after the `role` column and before the `actions` column:

```jsx
          {
            key: 'biometric',
            label: 'Sinh trắc học',
            render: (e) => (
              <div className="flex gap-1.5">
                {e.fingerprint_enrolled_at && <Badge tone="success">Vân tay ✓</Badge>}
                {e.face_enrolled_at && <Badge tone="success">Khuôn mặt ✓</Badge>}
              </div>
            ),
          },
```

In the `actions` column's `render` function, add a new button after the "Sửa" button, before "Đặt lại MK":

```jsx
                {e.device_user_id && (
                  <button type="button" onClick={() => openEnroll(e)} className="px-3 py-1.5 bg-primary-tint text-primary rounded-md text-xs font-semibold">Đăng ký sinh trắc học</button>
                )}
```

Add the enrollment modal JSX, as a sibling to the existing add/edit and profile modals (after the profile `<Modal>` block, before the import-result `<Modal>` block — or after all existing modals, order doesn't matter since they're independent):

```jsx
      <Modal
        open={!!enrollEmp}
        title={enrollEmp ? `Đăng ký sinh trắc học — ${enrollEmp.full_name}` : ''}
        onClose={closeEnroll}
        footer={
          enrollMessage ? (
            <Button variant="secondary" onClick={closeEnroll}>Đóng</Button>
          ) : (
            <>
              <Button variant="secondary" onClick={closeEnroll}>Huỷ</Button>
              <Button variant="primary" onClick={submitEnroll} disabled={!enrollDeviceId}>Gửi lệnh</Button>
            </>
          )
        }
      >
        {enrollMessage ? (
          <div className="text-sm text-success">{enrollMessage}</div>
        ) : (
          <div className="flex flex-col gap-3.5">
            <Select
              label="Loại"
              value={enrollType}
              onChange={(e) => setEnrollType(e.target.value)}
              options={[{ value: 'fingerprint', label: 'Vân tay' }, { value: 'face', label: 'Khuôn mặt' }]}
            />
            <Select
              label="Thiết bị"
              value={enrollDeviceId}
              onChange={(e) => setEnrollDeviceId(e.target.value)}
              options={[{ value: '', label: '— Chọn thiết bị —' }, ...devices.map((d) => ({ value: d.id, label: d.name }))]}
            />
            {enrollError && <div className="text-sm text-danger">{enrollError}</div>}
          </div>
        )}
      </Modal>
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd frontend && npm test -- --run Employees`
Expected: all PASS (3 new + every pre-existing test in this file — no regressions).

- [ ] **Step 6: Run the full frontend suite**

Run: `cd frontend && npm test -- --run`
Expected: all PASS, no regressions anywhere in the app.

- [ ] **Step 7: Commit**

```bash
git add frontend/src/api/employees.js frontend/src/pages/Employees.jsx frontend/src/pages/Employees.test.jsx
git commit -m "feat: add biometric enrollment modal + status badges to Employees page (DEV-09)"
```
