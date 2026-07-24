# Import Excel hàng loạt nhân viên Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** HR/Director upload file `.xlsx` để tạo nhiều nhân viên cùng lúc (EMP-09), best-effort theo từng dòng.

**Architecture:** Backend thêm 1 service mới (`employee_import_service.py`) đọc file bằng `openpyxl` (đã có sẵn dependency), resolve tên phòng ban/ca/cơ sở sang ID, rồi gọi lại `employee_service.create_employee()` đã có cho từng dòng — tái dùng toàn bộ validate/check trùng đã có sẵn. Mỗi dòng tự commit độc lập nên lỗi 1 dòng không ảnh hưởng dòng khác. Frontend thêm nút Import + modal kết quả trên trang Nhân viên.

**Tech Stack:** `openpyxl==3.1.2` (đã có sẵn trong `requirements.txt`, hiện dùng cho export) — không thêm dependency mới.

## Global Constraints

- Mật khẩu tự sinh qua `_generate_temp_password()` (đã có trong `employee_service.py`) — không đọc mật khẩu từ Excel.
- Xử lý lỗi best-effort: dòng hợp lệ vẫn tạo, dòng lỗi báo rõ theo số dòng, response luôn `200 OK`.
- Tối đa 500 dòng dữ liệu mỗi file (không tính header) — vượt quá → `400 TOO_MANY_ROWS`, không tạo dòng nào.
- Cột theo tên tiếng Việt, đúng thứ tự: `Họ tên`, `Email`, `Vai trò`, `Chức danh`, `Phòng ban`, `Ca làm`, `Cơ sở`, `Mã nhân viên (Device ID)`, `Cho phép remote`. Header không khớp (không phân biệt hoa/thường) → `400 INVALID_TEMPLATE`.
- `Phòng ban`/`Ca làm`/`Cơ sở` ghi bằng tên, resolve sang ID qua tra cứu không phân biệt hoa/thường + trim khoảng trắng; tên không tồn tại → lỗi dòng đó, không tạo.
- Không tự động gửi email cho nhân viên mới tạo qua import (ngoài scope) — response trả `temp_password` để HR tự gửi.

---

### Task 1: Backend — `POST /api/employees/import`

**Files:**
- Create: `backend/app/services/employee_import_service.py`
- Modify: `backend/app/api/employees.py`
- Test: `backend/tests/test_employee_import.py`

**Interfaces:**
- Consumes: `employee_service.create_employee(db, EmployeeCreate, caller_role)` (existing), `employee_service._generate_temp_password()` (existing), `Department`/`Shift`/`Office` models (existing).
- Produces: `employee_import_service.import_employees_from_excel(db: AsyncSession, file: UploadFile, caller_role: str) -> dict` — trả `{"created": [{"row": int, "employee_id": str, "email": str, "temp_password": str}], "errors": [{"row": int, "message": str}]}`. Route `POST /api/employees/import` — consumed bởi Task 2's frontend `importEmployees(file)`.

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/test_employee_import.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_employee_import.py -v`
Expected: FAIL — every test fails with `404 Not Found` (no `/api/employees/import` route registered yet).

- [ ] **Step 3: Write `backend/app/services/employee_import_service.py`**

```python
from io import BytesIO

from fastapi import UploadFile
from openpyxl import load_workbook
from pydantic import ValidationError
from sqlalchemy import select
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


def _cell(value) -> str:
    return str(value).strip() if value is not None else ""


def _format_validation_error(exc: ValidationError) -> str:
    first = exc.errors()[0]
    field = first["loc"][0] if first["loc"] else "?"
    return f"{field}: {first['msg']}"


async def import_employees_from_excel(db: AsyncSession, file: UploadFile, caller_role: str) -> dict:
    try:
        content = await file.read()
        wb = load_workbook(BytesIO(content), read_only=True, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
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

        created.append({
            "row": idx,
            "employee_id": str(employee.id),
            "email": employee.email,
            "temp_password": payload.password,
        })

    return {"created": created, "errors": errors}
```

- [ ] **Step 4: Add the route to `backend/app/api/employees.py`**

Add `File`/`UploadFile` are already imported at the top (used by the existing `/photo` route). Add a new import:

```python
from app.services import employee_import_service
```

(alongside the existing `from app.services import employee_service` line)

Add the route right after the existing `POST ""` (`create_employee`) route:

```python
@router.post("/import")
async def import_employees(
    file: UploadFile = File(...),
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    result = await employee_import_service.import_employees_from_excel(db, file, current["role"])
    return success_response(result)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_employee_import.py -v`
Expected: 8 passed.

- [ ] **Step 6: Run the full backend suite**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest --deselect tests/test_e2e_smoke.py::test_attlog_push_processed_by_real_worker_creates_attendance_record -q`
Expected: all pass, no regressions (count = previous total + 8).

- [ ] **Step 7: Commit**

```bash
git add backend/app/services/employee_import_service.py backend/app/api/employees.py backend/tests/test_employee_import.py
git commit -m "feat: add POST /api/employees/import for bulk Excel import (EMP-09)"
```

---

### Task 2: Frontend — Import Excel button + result modal trên `Employees.jsx`

**Files:**
- Modify: `frontend/src/api/employees.js`
- Modify: `frontend/src/pages/Employees.jsx`
- Test: `frontend/src/pages/Employees.test.jsx`

**Interfaces:**
- Consumes: `POST /api/employees/import` (Task 1) via new `importEmployees(file)` trong `frontend/src/api/employees.js`.

- [ ] **Step 1: Write the failing tests**

Modify `frontend/src/pages/Employees.test.jsx`:

Add `importEmployees: vi.fn()` to the existing `vi.mock('../api/employees', ...)` factory:

```javascript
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

Add `importEmployees` to the existing import line:

```javascript
import { getEmployees, createEmployee, uploadEmployeePhoto, importEmployees } from '../api/employees';
```

Append 2 new tests to the `describe('Employees', ...)` block:

```javascript
  it('imports employees from an Excel file and shows the result summary', async () => {
    importEmployees.mockResolvedValue({
      created: [{ row: 2, employee_id: 'new1', email: 'new1@company.com', temp_password: 'Xk9#mQ2p1234' }],
      errors: [{ row: 3, message: "Phòng ban 'Sales' không tồn tại" }],
    });
    render(<Employees />);
    await screen.findByText('Nguyen Van A');

    const file = new File(['fake xlsx content'], 'employees.xlsx', {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    });
    const input = screen.getByLabelText('Import Excel');
    fireEvent.change(input, { target: { files: [file] } });

    await waitFor(() => {
      expect(importEmployees).toHaveBeenCalledWith(file);
    });
    expect(await screen.findByText(/Đã tạo thành công/)).toBeInTheDocument();
    expect(screen.getByText(/Phòng ban 'Sales' không tồn tại/)).toBeInTheDocument();
  });

  it('shows an error message when the import request fails', async () => {
    importEmployees.mockRejectedValue({ response: { data: { error: { message: 'File không hợp lệ' } } } });
    render(<Employees />);
    await screen.findByText('Nguyen Van A');

    const file = new File(['not excel'], 'notes.txt', { type: 'text/plain' });
    const input = screen.getByLabelText('Import Excel');
    fireEvent.change(input, { target: { files: [file] } });

    expect(await screen.findByText('File không hợp lệ')).toBeInTheDocument();
  });
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- --run Employees`
Expected: FAIL — the 2 new tests fail (`screen.getByLabelText('Import Excel')` not found, no such control exists yet). The pre-existing tests still pass.

- [ ] **Step 3: Add `importEmployees` to `frontend/src/api/employees.js`**

Append at the end of the file:

```javascript
export async function importEmployees(file) {
  const formData = new FormData();
  formData.append('file', file);
  const { data } = await api.post('/api/employees/import', formData);
  return data.data;
}
```

- [ ] **Step 4: Wire the import button + result modal into `frontend/src/pages/Employees.jsx`**

Add `importEmployees` to the existing import line:

```javascript
import { createEmployee, updateEmployee, deleteEmployee, resetEmployeePassword, uploadEmployeePhoto, importEmployees } from '../api/employees';
```

Add new state, right after the existing `const [photoError, setPhotoError] = useState('');` line:

```javascript
  const [importResult, setImportResult] = useState(null);
  const [importError, setImportError] = useState('');
```

Add a new handler, right after the existing `handlePhotoUpload` function:

```javascript
  async function handleImportEmployees(e) {
    const file = e.target.files[0];
    if (!file) return;
    setImportError('');
    setImportResult(null);
    try {
      const result = await importEmployees(file);
      setImportResult(result);
      refetch();
    } catch (err) {
      setImportError(err.response?.data?.error?.message || 'Không import được file');
    } finally {
      e.target.value = '';
    }
  }
```

Replace the header row (the `<div className="flex justify-between items-center mb-5">` block containing the page title and "+ Thêm nhân viên" button):

```jsx
      <div className="flex justify-between items-center mb-5">
        <div className="text-[22px] font-extrabold font-display">Nhân viên</div>
        <Button variant="primary" onClick={openCreate}>+ Thêm nhân viên</Button>
      </div>
```

with:

```jsx
      <div className="flex justify-between items-center mb-1">
        <div className="text-[22px] font-extrabold font-display">Nhân viên</div>
        <div className="flex items-center gap-3">
          <label className="px-4 py-2 bg-surface-sunken text-ink-600 rounded-lg text-sm font-semibold cursor-pointer">
            Import Excel
            <input type="file" accept=".xlsx" aria-label="Import Excel" onChange={handleImportEmployees} className="hidden" />
          </label>
          <Button variant="primary" onClick={openCreate}>+ Thêm nhân viên</Button>
        </div>
      </div>
      <div className="text-[11.5px] text-ink-400 mb-4">
        Cột file Excel: Họ tên, Email, Vai trò, Chức danh, Phòng ban, Ca làm, Cơ sở, Mã nhân viên (Device ID), Cho phép remote
      </div>
```

Add `{importError && <div className="text-sm text-danger mb-2">{importError}</div>}` right after the existing `{actionError && ...}` line.

Add the result Modal, right after the closing `</Modal>` of the employee-profile modal (EMP-08) — the last `</Modal>` currently in the file, immediately before the component's final closing `</div>`:

```jsx
      <Modal
        open={!!importResult}
        title="Kết quả import"
        onClose={() => setImportResult(null)}
        footer={<Button variant="secondary" onClick={() => setImportResult(null)}>Đóng</Button>}
      >
        {importResult && (
          <div className="min-w-[420px]">
            <div className="text-[13.5px] mb-3">
              Đã tạo thành công <strong>{importResult.created.length}</strong> nhân viên.
            </div>
            {importResult.errors.length > 0 && (
              <div>
                <div className="text-[13px] font-semibold text-danger mb-2">{importResult.errors.length} dòng lỗi:</div>
                <ul className="text-[13px] text-danger flex flex-col gap-1">
                  {importResult.errors.map((err) => (
                    <li key={err.row}>Dòng {err.row}: {err.message}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </Modal>
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd frontend && npm test -- --run Employees`
Expected: all tests pass (pre-existing + 2 new).

- [ ] **Step 6: Run the full frontend suite**

Run: `cd frontend && npm test -- --run`
Expected: all pass, no regressions, output pristine.

- [ ] **Step 7: Commit**

```bash
git add frontend/src/api/employees.js frontend/src/pages/Employees.jsx frontend/src/pages/Employees.test.jsx
git commit -m "feat: add Import Excel button + result modal to Employees page (EMP-09)"
```

---

After both tasks: dispatch a task review for each (per `superpowers:subagent-driven-development`), then a final whole-branch review covering: does the department/shift/office name lookup genuinely stay case-insensitive and trimmed on both sides (Excel cell AND DB name)? Does a row-level failure from `create_employee` (e.g. `IntegrityError`-derived `AppError`) ever leave the shared `db` session in a state that poisons the NEXT row's `create_employee` call? Then `superpowers:finishing-a-development-branch`.
