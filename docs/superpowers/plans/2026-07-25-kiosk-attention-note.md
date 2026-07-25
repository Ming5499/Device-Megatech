# KIOSK-03 Attention Note Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let HR/Director attach a short administrative-reminder note to an employee, shown once (in warning-yellow, not disciplinary red) at the kiosk the next time that employee's attendance activity appears there, then auto-hidden until the note is changed again.

**Architecture:** Two new nullable columns on `employees` (`attention_note`, `attention_note_acknowledged_at`) carry the whole feature — no new tables. Backend: `update_employee` resets the acknowledgement whenever the note's content actually changes; the two kiosk read paths that already produce per-employee activity (`get_recent_events`, `kiosk_manual_attendance`) surface the note exactly once by checking-and-clearing `attention_note_acknowledged_at` in the same call that would otherwise show the event. Frontend: `Employees.jsx` gets a note field (edit-only) + a small pending-badge; `Kiosk.jsx` renders the note as a warning-toned highlight wherever it appears in the two existing screens (recent-events feed, manual check-in result).

**Tech Stack:** FastAPI/SQLAlchemy/Alembic (backend), React (frontend), pytest-asyncio/Vitest (tests). No new dependencies.

## Global Constraints

- Ý nghĩa: nhắc nhở hành chính, KHÔNG phải cảnh báo kỷ luật/an ninh. Banner màu **vàng** (`warning` token), không phải đỏ như PRD gốc ghi.
- Chỉ 1 ghi chú hiện tại mỗi nhân viên — sửa là ghi đè, không có lịch sử/nhiều ghi chú.
- Không audit log riêng cho việc sửa `attention_note`.
- Không cho nhân viên tự xem ghi chú của mình qua bất kỳ endpoint self-service nào.
- Không áp dụng cho `list_kiosk_employees` (gõ tìm tên) — chỉ 2 điểm chạm có sự kiện chấm công thật: `get_recent_events`, `kiosk_manual_attendance`.
- Field `attention_note` chỉ sửa được qua `PATCH /api/employees/{id}` (`EmployeeUpdate`) — không thêm vào `EmployeeCreate`/form tạo mới; frontend chỉ hiện field này ở chế độ sửa (`editingId` khác `null`), giống pattern có sẵn của "Đổi ảnh đại diện".
- Mỗi task chạy `pytest -m asyncio` verbatim cho file test liên quan — nhắc lại quy ước đã ghi nhiều lần trong `docs/decisions.md`: **mọi hàm test `async def` phải có `@pytest.mark.asyncio`**, thiếu decorator này khiến pytest-asyncio (`Mode.STRICT`) **skip** thay vì fail, tạo cảm giác pass giả.
- Backend venv: `cd backend && .venv312/Scripts/python.exe -m pytest ...`. Migration áp dụng cả 2 DB: `fuwa_db` (mặc định) và `fuwa_db_test` (`DATABASE_URL=<TEST_DATABASE_URL từ .env> .venv312/Scripts/python.exe -m alembic upgrade head`).
- Commit một lần sau mỗi task, sau khi test pass.

---

### Task 1: Schema — `employees.attention_note` + `attention_note_acknowledged_at`

**Files:**
- Create: `backend/migrations/versions/0005_employee_attention_note.py`
- Modify: `backend/app/models/employee.py`
- Modify: `docs/fuwa_ams_erd.sql`
- Test: `backend/tests/test_employee_attention_note_migration.py`

**Interfaces:**
- Produces: `Employee.attention_note: str | None`, `Employee.attention_note_acknowledged_at: datetime | None` (SQLAlchemy attributes) — every later task reads/writes these two attribute names exactly.

- [ ] **Step 1: Write the failing schema test**

Create `backend/tests/test_employee_attention_note_migration.py`:

```python
import pytest
from sqlalchemy import text


@pytest.mark.asyncio
async def test_employees_table_has_attention_note_columns(db_session):
    result = await db_session.execute(
        text("SELECT column_name, is_nullable FROM information_schema.columns WHERE table_name = 'employees' "
             "AND column_name IN ('attention_note', 'attention_note_acknowledged_at')")
    )
    rows = {row[0]: row[1] for row in result.all()}
    assert rows == {"attention_note": "YES", "attention_note_acknowledged_at": "YES"}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_employee_attention_note_migration.py -v`
Expected: FAIL — `rows` is `{}` (columns don't exist yet).

- [ ] **Step 3: Write the migration**

Create `backend/migrations/versions/0005_employee_attention_note.py`:

```python
"""employees.attention_note + attention_note_acknowledged_at (KIOSK-03)

Revision ID: 0005
Revises: 0004
Create Date: 2026-07-25

"""
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE employees
            ADD COLUMN attention_note TEXT,
            ADD COLUMN attention_note_acknowledged_at TIMESTAMPTZ
    """)
    op.execute("""
        COMMENT ON COLUMN employees.attention_note IS
        'Ghi chú nhắc nhở hành chính hiển thị cho bảo vệ tại kiosk khi NV chấm công (KIOSK-03, thêm 2026-07-25, xem docs/decisions.md) — không phải cảnh báo kỷ luật/an ninh.'
    """)
    op.execute("""
        COMMENT ON COLUMN employees.attention_note_acknowledged_at IS
        'NULL = ghi chú đang chờ hiện ở kiosk (chưa từng hiện từ lần đặt/sửa gần nhất). Set = NOW() ngay khi ghi chú được trả về trong 1 response tới kiosk lần đầu tiên.'
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE employees DROP COLUMN IF EXISTS attention_note_acknowledged_at")
    op.execute("ALTER TABLE employees DROP COLUMN IF EXISTS attention_note")
```

- [ ] **Step 4: Apply the migration to both databases**

Run: `cd backend && .venv312/Scripts/python.exe -m alembic upgrade head` (applies to `fuwa_db`)
Then, using the `TEST_DATABASE_URL` value from this project's `.env` file: `cd backend && DATABASE_URL=<value of TEST_DATABASE_URL from .env> .venv312/Scripts/python.exe -m alembic upgrade head` (applies to `fuwa_db_test`, the database the test suite actually runs against).

- [ ] **Step 5: Run test to verify it passes**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_employee_attention_note_migration.py -v`
Expected: PASS.

- [ ] **Step 6: Add the two fields to the `Employee` model**

In `backend/app/models/employee.py`, add to the imports:

```python
from sqlalchemy import Boolean, String, Text
```

(already imports `Text` — no import change needed, `Text` is already there for `photo_url`.)

Add these two lines to the `Employee` class, after `updated_at`:

```python
    attention_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    attention_note_acknowledged_at = mapped_column(TIMESTAMP(timezone=True), nullable=True)
```

- [ ] **Step 7: Update the ERD reference doc**

In `docs/fuwa_ams_erd.sql`, find the `employees` table definition (`CREATE TABLE employees (...)`, currently ending with the `CONSTRAINT chk_employees_email_format` line before the closing `);`). Add the two new columns right after `updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),`:

```sql
    attention_note                TEXT,
    attention_note_acknowledged_at TIMESTAMPTZ,
```

Add two `COMMENT ON COLUMN` lines near the existing `employees` comments (after the `employees.allow_remote` comment):

```sql
COMMENT ON COLUMN employees.attention_note IS 'Ghi chú nhắc nhở hành chính hiển thị cho bảo vệ tại kiosk khi NV chấm công (KIOSK-03, thêm 2026-07-25, xem docs/decisions.md) — không phải cảnh báo kỷ luật/an ninh.';
COMMENT ON COLUMN employees.attention_note_acknowledged_at IS 'NULL = ghi chú đang chờ hiện ở kiosk. Set = NOW() ngay khi ghi chú được trả về trong 1 response tới kiosk lần đầu tiên.';
```

- [ ] **Step 8: Run the full backend suite to confirm no regressions**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest --deselect tests/test_e2e_smoke.py::test_attlog_push_processed_by_real_worker_creates_attendance_record -q`
Expected: all PASS (established convention — the real-subprocess e2e test is excluded from standard runs, per every prior plan in this repo).

- [ ] **Step 9: Commit**

```bash
git add backend/migrations/versions/0005_employee_attention_note.py backend/app/models/employee.py backend/tests/test_employee_attention_note_migration.py docs/fuwa_ams_erd.sql
git commit -m "feat: add employees.attention_note + attention_note_acknowledged_at columns (KIOSK-03)"
```

---

### Task 2: Backend — set/edit the note via `PATCH /api/employees/{id}`

**Files:**
- Modify: `backend/app/schemas/employee.py`
- Modify: `backend/app/services/employee_service.py`
- Test: `backend/tests/test_employees.py`

**Interfaces:**
- Consumes: `Employee.attention_note`, `Employee.attention_note_acknowledged_at` (Task 1).
- Produces: `to_employee_out(db, employee)` return dict gains two keys: `"attention_note": str | None`, `"attention_note_acknowledged_at": str | None` (ISO datetime string or `None`) — Task 4 (frontend) reads exactly these two key names from `GET /api/employees` and `PATCH /api/employees/{id}` responses.

- [ ] **Step 1: Write the failing tests**

Add to `backend/tests/test_employees.py`, immediately after the existing `test_update_employee_success` test (currently ends around line 281-282, right before `test_hr_cannot_update_director_returns_403`):

```python
@pytest.mark.asyncio
async def test_update_employee_sets_attention_note_and_leaves_it_unacknowledged(client, db_session):
    token = await _login_as(client, db_session, "hr-note1@company.com")
    emp_id = await _insert_employee(db_session, "target-note1@company.com")
    await db_session.commit()

    response = await client.patch(
        f"/api/employees/{emp_id}",
        json={"attention_note": "Nhắc gặp HR gấp"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["attention_note"] == "Nhắc gặp HR gấp"
    assert data["attention_note_acknowledged_at"] is None


@pytest.mark.asyncio
async def test_update_employee_reacknowledging_same_note_value_does_not_reset_acknowledged_at(client, db_session):
    token = await _login_as(client, db_session, "hr-note2@company.com")
    emp_id = await _insert_employee(db_session, "target-note2@company.com")
    await db_session.commit()

    await client.patch(
        f"/api/employees/{emp_id}",
        json={"attention_note": "Nhắc gặp HR gấp"},
        headers={"Authorization": f"Bearer {token}"},
    )
    await db_session.execute(
        text("UPDATE employees SET attention_note_acknowledged_at = NOW() WHERE id = :id"),
        {"id": emp_id},
    )
    await db_session.commit()

    response = await client.patch(
        f"/api/employees/{emp_id}",
        json={"attention_note": "Nhắc gặp HR gấp"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["attention_note_acknowledged_at"] is not None


@pytest.mark.asyncio
async def test_update_employee_changing_note_value_resets_acknowledged_at(client, db_session):
    token = await _login_as(client, db_session, "hr-note3@company.com")
    emp_id = await _insert_employee(db_session, "target-note3@company.com")
    await db_session.commit()

    await client.patch(
        f"/api/employees/{emp_id}",
        json={"attention_note": "Nhắc gặp HR gấp"},
        headers={"Authorization": f"Bearer {token}"},
    )
    await db_session.execute(
        text("UPDATE employees SET attention_note_acknowledged_at = NOW() WHERE id = :id"),
        {"id": emp_id},
    )
    await db_session.commit()

    response = await client.patch(
        f"/api/employees/{emp_id}",
        json={"attention_note": "Thiếu giấy tờ, nộp lại"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["attention_note"] == "Thiếu giấy tờ, nộp lại"
    assert data["attention_note_acknowledged_at"] is None
```

Check the top of `backend/tests/test_employees.py` already imports `text` from `sqlalchemy` (it does, used by `_insert_employee`) — no new import needed.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_employees.py -v -k attention_note`
Expected: FAIL — `data["attention_note"]` raises `KeyError` (field doesn't exist in the response yet).

- [ ] **Step 3: Add `attention_note` to `EmployeeUpdate` and to the response dict**

In `backend/app/schemas/employee.py`, add one field to `EmployeeUpdate` (after `allow_remote`):

```python
class EmployeeUpdate(BaseModel):
    full_name: str | None = None
    job_title: str | None = None
    department_id: str | None = None
    office_id: str | None = None
    shift_id: str | None = None
    device_user_id: str | None = None
    allow_remote: bool | None = None
    attention_note: str | None = None
```

In `backend/app/services/employee_service.py`, add the two new keys to `to_employee_out`'s returned dict (after `"is_active": employee.is_active,`):

```python
        "is_active": employee.is_active,
        "attention_note": employee.attention_note,
        "attention_note_acknowledged_at": (
            employee.attention_note_acknowledged_at.isoformat() if employee.attention_note_acknowledged_at else None
        ),
```

- [ ] **Step 4: Run tests to verify the first one passes, and see the reset-logic tests still fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_employees.py -v -k attention_note`
Expected: `test_update_employee_sets_attention_note_and_leaves_it_unacknowledged` PASSES (this is genuinely already correct — a brand-new note where `attention_note_acknowledged_at` was never set is naturally `NULL`). The other 2 tests still FAIL, since nothing resets `attention_note_acknowledged_at` on a real content change yet.

- [ ] **Step 5: Implement the reset logic in `update_employee`**

Replace `update_employee` in `backend/app/services/employee_service.py`:

```python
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
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_employees.py -v`
Expected: all PASS (including the 3 new + every pre-existing test in this file — no regressions).

- [ ] **Step 7: Commit**

```bash
git add backend/app/schemas/employee.py backend/app/services/employee_service.py backend/tests/test_employees.py
git commit -m "feat: let HR/Director set an attention_note on an employee (KIOSK-03)"
```

---

### Task 3: Backend — surface the note once at the two kiosk activity endpoints

**Files:**
- Modify: `backend/app/services/kiosk_service.py`
- Test: `backend/tests/test_kiosk.py`

**Interfaces:**
- Consumes: `Employee.attention_note`, `Employee.attention_note_acknowledged_at` (Task 1).
- Produces: `get_recent_events(...)` result dicts and `kiosk_manual_attendance(...)` result dict both gain an **optional** key `"attention_note"` — present (non-empty string) only when that employee had a pending note at the moment of that call; absent entirely otherwise. Task 5 (frontend) checks for the presence of this key.

- [ ] **Step 1: Write the failing tests**

Add to `backend/tests/test_kiosk.py`, after `test_recent_events_filters_by_kiosk_device` (uses the same fixtures already defined earlier in the file — `_insert_device`, `_insert_kiosk_token`, `_insert_shift`, `_insert_employee_with_dept`, `_insert_device_event_and_record`):

```python
@pytest.mark.asyncio
async def test_recent_events_includes_and_then_acknowledges_a_pending_attention_note(db_session):
    device_id = await _insert_device(db_session)
    kiosk_id, token = await _insert_kiosk_token(db_session, device_id)
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee_with_dept(db_session, shift_id)
    await db_session.execute(
        text("UPDATE employees SET attention_note = 'Nhắc gặp HR gấp' WHERE id = :id"),
        {"id": emp_id},
    )
    await db_session.commit()
    await _insert_device_event_and_record(db_session, device_id, emp_id, shift_id)

    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)

    first = await kiosk_service.get_recent_events(db_session, kiosk, limit=20)
    assert first[0]["attention_note"] == "Nhắc gặp HR gấp"

    second = await kiosk_service.get_recent_events(db_session, kiosk, limit=20)
    assert "attention_note" not in second[0]


@pytest.mark.asyncio
async def test_recent_events_omits_attention_note_key_when_employee_has_none(db_session):
    device_id = await _insert_device(db_session)
    kiosk_id, token = await _insert_kiosk_token(db_session, device_id)
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee_with_dept(db_session, shift_id)
    await _insert_device_event_and_record(db_session, device_id, emp_id, shift_id)

    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    events = await kiosk_service.get_recent_events(db_session, kiosk, limit=20)

    assert "attention_note" not in events[0]
```

Add to `backend/tests/test_kiosk.py`, after the existing `kiosk_manual_attendance` tests (search for `async def test_kiosk_manual_attendance_check_in_creates_record` to find that group, add these alongside them — they need the same `_insert_employee_with_dept`/`_insert_kiosk_token`/`_insert_shift` fixtures already used there):

```python
@pytest.mark.asyncio
async def test_kiosk_manual_attendance_check_in_includes_and_acknowledges_pending_attention_note(db_session):
    office_id = await _insert_office(db_session)
    device_id = await _insert_device(db_session, office_id=office_id)
    _, token = await _insert_kiosk_token(db_session, device_id, office_id=office_id)
    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee_with_dept(db_session, shift_id, office_id=office_id)
    await db_session.execute(
        text("UPDATE employees SET attention_note = 'Thiếu giấy tờ, nộp lại' WHERE id = :id"),
        {"id": emp_id},
    )
    await db_session.commit()

    result = await kiosk_service.kiosk_manual_attendance(db_session, kiosk, emp_id, "check_in")
    assert result["attention_note"] == "Thiếu giấy tờ, nộp lại"

    result2 = await kiosk_service.kiosk_manual_attendance(db_session, kiosk, emp_id, "check_out")
    assert "attention_note" not in result2
```

Confirm `test_kiosk.py` already imports `text` from `sqlalchemy` at the top (it does — used throughout the file's `_insert_*` helpers) — no new import needed.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_kiosk.py -v -k attention_note`
Expected: FAIL — `KeyError: 'attention_note'` on the first assertion of each new test (neither function includes the key yet).

- [ ] **Step 3: Implement in `get_recent_events`**

Replace `get_recent_events` in `backend/app/services/kiosk_service.py`:

```python
async def get_recent_events(db: AsyncSession, kiosk: KioskToken, limit: int = 20) -> list[dict]:
    rows = (
        await db.execute(
            select(DeviceEvent, AttendanceRecord, Employee, Department)
            .join(AttendanceRecord, AttendanceRecord.source_event_id == DeviceEvent.id)
            .join(Employee, Employee.id == AttendanceRecord.employee_id)
            .outerjoin(Department, Department.id == Employee.department_id)
            .where(DeviceEvent.device_id == kiosk.device_id)
            .order_by(DeviceEvent.event_time.desc())
            .limit(limit)
        )
    ).all()
    results = []
    any_acknowledged = False
    for event, rec, emp, dept in rows:
        item = {
            "employee_name": emp.full_name,
            "photo_url": emp.photo_url,
            "department": dept.name if dept else None,
            "check_in_time": rec.check_in_time.isoformat() if rec.check_in_time else None,
            "status": rec.status,
            "status_label": STATUS_LABELS.get(rec.status, rec.status),
            "verify_mode": event.verify_mode,
        }
        if emp.attention_note and emp.attention_note_acknowledged_at is None:
            item["attention_note"] = emp.attention_note
            emp.attention_note_acknowledged_at = datetime.now(timezone.utc)
            any_acknowledged = True
        results.append(item)
    if any_acknowledged:
        await db.commit()
    return results
```

(`datetime`/`timezone` are already imported at the top of this file — used by `kiosk_manual_attendance`.)

- [ ] **Step 4: Implement in `kiosk_manual_attendance`**

In `backend/app/services/kiosk_service.py`, replace the final 3 lines of `kiosk_manual_attendance` (currently `await db.commit()`, `await db.refresh(record)`, `return {"id": str(record.id), "status": record.status, "type": record.type}`):

```python
    attention_note = None
    if employee.attention_note and employee.attention_note_acknowledged_at is None:
        attention_note = employee.attention_note
        employee.attention_note_acknowledged_at = now
        db.add(employee)

    await db.commit()
    await db.refresh(record)
    result = {"id": str(record.id), "status": record.status, "type": record.type}
    if attention_note:
        result["attention_note"] = attention_note
    return result
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_kiosk.py -v`
Expected: all PASS (including the 4 new + every pre-existing test in this file).

- [ ] **Step 6: Run the full backend suite**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest --deselect tests/test_e2e_smoke.py::test_attlog_push_processed_by_real_worker_creates_attendance_record -q`
Expected: all PASS.

- [ ] **Step 7: Commit**

```bash
git add backend/app/services/kiosk_service.py backend/tests/test_kiosk.py
git commit -m "feat: surface pending attention_note once at kiosk recent-events and manual check-in (KIOSK-03)"
```

---

### Task 4: Frontend — `Employees.jsx` note field + pending badge

**Files:**
- Modify: `frontend/src/pages/Employees.jsx`
- Test: `frontend/src/pages/Employees.test.jsx`

**Interfaces:**
- Consumes: `updateEmployee(id, payload)` (`frontend/src/api/employees.js`, unchanged signature — `payload` is a plain object, this task adds one more key to it). `employee.attention_note` / `employee.attention_note_acknowledged_at` from `GET /api/employees` list items (Task 2's `to_employee_out` shape).

- [ ] **Step 1: Write the failing tests**

Add to `frontend/src/pages/Employees.test.jsx`, after the existing `it('uploads a photo for an existing employee from the edit modal', ...)` test:

```jsx
  it('submits an updated attention_note from the edit modal', async () => {
    render(<Employees />);
    await screen.findByText('Nguyen Van A');

    fireEvent.click(screen.getByText('Sửa'));
    fireEvent.change(screen.getByLabelText('Ghi chú cần chú ý'), { target: { value: 'Nhắc gặp HR gấp' } });
    fireEvent.click(screen.getByRole('button', { name: 'Lưu' }));

    await waitFor(() => {
      expect(updateEmployee).toHaveBeenCalledWith('e1', expect.objectContaining({ attention_note: 'Nhắc gặp HR gấp' }));
    });
  });

  it('shows a pending badge next to an employee with an unacknowledged attention_note', async () => {
    getEmployees.mockResolvedValue({
      employees: [
        {
          id: 'e1', full_name: 'Nguyen Van A', email: 'a@b.com', role: 'EMPLOYEE', job_title: 'Dev',
          department: { id: 'd1', name: 'IT' }, office: null, shift: { id: 's1', name: 'Ca sáng' },
          device_user_id: '007', allow_remote: false, is_active: true,
          attention_note: 'Nhắc gặp HR gấp', attention_note_acknowledged_at: null,
        },
      ],
      meta: { total: 1, page: 1, per_page: 50 },
    });
    render(<Employees />);
    await screen.findByText('Nguyen Van A');
    expect(screen.getByText('Chờ thông báo')).toBeInTheDocument();
  });

  it('does not show a pending badge once the attention_note has been acknowledged', async () => {
    getEmployees.mockResolvedValue({
      employees: [
        {
          id: 'e1', full_name: 'Nguyen Van A', email: 'a@b.com', role: 'EMPLOYEE', job_title: 'Dev',
          department: { id: 'd1', name: 'IT' }, office: null, shift: { id: 's1', name: 'Ca sáng' },
          device_user_id: '007', allow_remote: false, is_active: true,
          attention_note: 'Nhắc gặp HR gấp', attention_note_acknowledged_at: '2026-07-25T02:00:00+00:00',
        },
      ],
      meta: { total: 1, page: 1, per_page: 50 },
    });
    render(<Employees />);
    await screen.findByText('Nguyen Van A');
    expect(screen.queryByText('Chờ thông báo')).not.toBeInTheDocument();
  });
```

Add `updateEmployee` to the imported mocks at the top of the file (currently only `getEmployees, createEmployee, uploadEmployeePhoto, importEmployees` are imported from `'../api/employees'` for use in tests — `updateEmployee` is already mocked in the `vi.mock` block but not imported for assertions):

```jsx
import { getEmployees, createEmployee, updateEmployee, uploadEmployeePhoto, importEmployees } from '../api/employees';
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- --run Employees`
Expected: FAIL — `screen.getByLabelText('Ghi chú cần chú ý')` throws (no such field yet); `screen.getByText('Chờ thông báo')` throws (no such badge yet).

- [ ] **Step 3: Add the field to the edit form**

In `frontend/src/pages/Employees.jsx`, in `openEdit` (around line 65-82), add `attention_note` to the form state built from the clicked employee:

```jsx
  function openEdit(emp) {
    setEditingId(emp.id);
    setForm({
      full_name: emp.full_name,
      email: emp.email,
      password: '',
      role: emp.role,
      job_title: emp.job_title || '',
      department_id: emp.department?.id || '',
      office_id: emp.office?.id || '',
      shift_id: emp.shift?.id || '',
      device_user_id: emp.device_user_id || '',
      allow_remote: emp.allow_remote,
      photo_url: emp.photo_url || '',
      attention_note: emp.attention_note || '',
    });
    setSaveError('');
    setOpen(true);
  }
```

In `submit()` (around line 84-116), add `attention_note` to the `updateEmployee` payload only (not `createEmployee` — per this task's scope, the note is edit-only):

```jsx
      if (editingId) {
        await updateEmployee(editingId, {
          full_name: form.full_name,
          job_title: form.job_title || null,
          department_id: form.department_id || null,
          office_id: form.office_id || null,
          shift_id: form.shift_id || null,
          device_user_id: form.device_user_id || null,
          allow_remote: form.allow_remote,
          attention_note: form.attention_note || null,
        });
```

Add the `Input` field to the modal JSX (inside the `{editingId && (...)}` block that already exists for the photo-upload row, around line 302-314 — add this as a new sibling row right after that block, still inside the modal's `<div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">`). `Input` (`frontend/src/components/forms/Input.jsx`) renders `label` as a real `<label htmlFor={id}>` bound to the `<input>` via `useId()` — it does not accept `aria-label`, so use `label` here to get a working `getByLabelText('Ghi chú cần chú ý')` match, exactly like every other field in this form (`<Input label="Họ tên" ... />` etc.):

```jsx
          {editingId && (
            <div className="sm:col-span-2">
              <Input
                label="Ghi chú cần chú ý"
                placeholder="VD: Nhắc gặp HR gấp"
                value={form.attention_note}
                onChange={(e) => setForm({ ...form, attention_note: e.target.value })}
              />
            </div>
          )}
```

- [ ] **Step 4: Add the pending badge to the table**

In `frontend/src/pages/Employees.jsx`, find the `full_name` column definition inside the `<Table columns={[...]}>` call (around line 258-266):

```jsx
          {
            key: 'full_name',
            label: 'Họ tên',
            render: (e) => (
              <span className="font-semibold text-primary cursor-pointer" onClick={() => openProfile(e)}>
                {e.full_name}
              </span>
            ),
          },
```

Replace with:

```jsx
          {
            key: 'full_name',
            label: 'Họ tên',
            render: (e) => (
              <span className="flex items-center gap-2">
                <span className="font-semibold text-primary cursor-pointer" onClick={() => openProfile(e)}>
                  {e.full_name}
                </span>
                {e.attention_note && !e.attention_note_acknowledged_at && <Badge tone="warning">Chờ thông báo</Badge>}
              </span>
            ),
          },
```

(`Badge` is already imported at the top of this file — used elsewhere for the role column.)

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd frontend && npm test -- --run Employees`
Expected: all PASS (3 new + every pre-existing test in this file — no regressions).

- [ ] **Step 6: Commit**

```bash
git add frontend/src/pages/Employees.jsx frontend/src/pages/Employees.test.jsx
git commit -m "feat: add attention_note field + pending badge to Employees page (KIOSK-03)"
```

---

### Task 5: Frontend — `Kiosk.jsx` warning highlight

**Files:**
- Modify: `frontend/src/pages/Kiosk.jsx`
- Test: `frontend/src/pages/Kiosk.test.jsx`

**Interfaces:**
- Consumes: `attention_note` optional key on `getRecentEvents()` result items and on `postKioskManualAttendance()`'s result object (Task 3's backend shape — key present only when pending).

- [ ] **Step 1: Write the failing tests**

Add to `frontend/src/pages/Kiosk.test.jsx`, after the existing `it('polls recent-events every 5 seconds and renders the feed', ...)` test:

```jsx
  it('highlights a recent-events row that carries a pending attention_note', async () => {
    getRecentEvents.mockResolvedValue([
      { employee_name: 'Nguyen Van A', photo_url: null, department: 'IT', check_in_time: '2026-07-23T01:00:00+00:00', status: 'on_time', status_label: 'Đúng giờ', verify_mode: 'face', attention_note: 'Nhắc gặp HR gấp' },
    ]);
    render(<Kiosk />);
    await screen.findByText('Nguyen Van A');
    expect(screen.getByText('Nhắc gặp HR gấp')).toBeInTheDocument();
  });

  it('does not render an attention_note line for a recent-events row without one', async () => {
    render(<Kiosk />);
    await screen.findByText('Nguyen Van A');
    expect(screen.queryByText(/Nhắc |Thiếu /)).not.toBeInTheDocument();
  });
```

Add to `frontend/src/pages/Kiosk.test.jsx`, after the existing `it('submits the forgot-badge manual attendance flow', ...)` test:

```jsx
  it('shows the attention_note in the forgot-badge result when the response carries one', async () => {
    searchKioskEmployees.mockResolvedValue([{ id: 'e1', full_name: 'Tran Van B', photo_url: null, department: 'HR' }]);
    postKioskManualAttendance.mockResolvedValue({ id: 'r1', status: 'on_time', type: 'manual', attention_note: 'Thiếu giấy tờ, nộp lại' });
    render(<Kiosk />);
    await screen.findByText('Nguyen Van A');

    fireEvent.click(screen.getByRole('button', { name: 'NV quên thẻ' }));
    fireEvent.change(screen.getByPlaceholderText('Tìm nhân viên...'), { target: { value: 'Tran' } });
    await screen.findByText('Tran Van B');
    fireEvent.click(screen.getByText('Tran Van B'));
    fireEvent.click(screen.getByRole('button', { name: 'Check-in' }));

    expect(await screen.findByText('Thiếu giấy tờ, nộp lại')).toBeInTheDocument();
  });
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- --run Kiosk`
Expected: FAIL — the 2 new recent-events assertions and the manual-result assertion all throw (nothing renders `attention_note` yet).

- [ ] **Step 3: Render the note in the recent-events list**

In `frontend/src/pages/Kiosk.jsx`, replace the recent-events row block (currently lines 148-156):

```jsx
        {events.map((e, i) => (
          <div key={i} className="bg-white border border-line rounded-xl p-4 flex items-center justify-between">
            <div>
              <div className="font-semibold">{e.employee_name}</div>
              <div className="text-xs text-ink-400">{e.department}</div>
            </div>
            <div className="text-sm">{e.status_label}</div>
          </div>
        ))}
```

with:

```jsx
        {events.map((e, i) => (
          <div
            key={i}
            className={`border rounded-xl p-4 flex items-center justify-between ${
              e.attention_note ? 'bg-warning-tint border-warning' : 'bg-white border-line'
            }`}
          >
            <div>
              <div className="font-semibold">{e.employee_name}</div>
              <div className="text-xs text-ink-400">{e.department}</div>
              {e.attention_note && <div className="text-xs text-[#8A6D1A] font-semibold mt-1">{e.attention_note}</div>}
            </div>
            <div className="text-sm">{e.status_label}</div>
          </div>
        ))}
```

(`text-[#8A6D1A]` matches the existing dark-warning-ink color already used for the Dashboard's late-no-checkin banner text, `frontend/src/pages/Dashboard.jsx` — reuse it here for the same reason: no lighter `warning`-family token is legible as body text.)

- [ ] **Step 4: Render the note in the manual check-in result**

In `frontend/src/pages/Kiosk.jsx`, find the manual-attendance result block (currently `{manualResult && <div className="text-sm text-success">Đã ghi nhận: {manualResult.status}</div>}`, around line 207):

```jsx
          {manualResult && <div className="text-sm text-success">Đã ghi nhận: {manualResult.status}</div>}
```

Replace with:

```jsx
          {manualResult && (
            <>
              <div className="text-sm text-success">Đã ghi nhận: {manualResult.status}</div>
              {manualResult.attention_note && (
                <div className="text-sm text-[#8A6D1A] font-semibold bg-warning-tint rounded-lg px-3 py-2">{manualResult.attention_note}</div>
              )}
            </>
          )}
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd frontend && npm test -- --run Kiosk`
Expected: all PASS (3 new + every pre-existing test in this file).

- [ ] **Step 6: Run the full frontend suite**

Run: `cd frontend && npm test -- --run`
Expected: all PASS, no regressions anywhere in the app.

- [ ] **Step 7: Commit**

```bash
git add frontend/src/pages/Kiosk.jsx frontend/src/pages/Kiosk.test.jsx
git commit -m "feat: highlight pending attention_note at the kiosk (KIOSK-03)"
```
