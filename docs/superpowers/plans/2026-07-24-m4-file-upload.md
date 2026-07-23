# M4 — File Upload (Employee Photo + Company Logo + Settings) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship `EMP-07` (employee photo upload) and `SET-03` (company logo upload), plus the previously-unbuilt `GET`/`PATCH /api/settings` (§8.1-8.2) that `SET-03` needs a home on, per `docs/superpowers/specs/2026-07-24-m4-file-upload-design.md`.

**Architecture:** One shared image-validation/resize/save helper (`upload_service.py`) used by both the employee-photo and company-logo endpoints — avoids duplicating size/format/resize logic. Files land on a Docker-volume-backed `uploads/` directory served back via FastAPI's `StaticFiles` mount. Settings is genuinely new backend surface (no prior file existed), built alongside the logo upload since neither is useful without the other.

**Tech Stack:** FastAPI async + SQLAlchemy 2.0 async (backend, unchanged), `Pillow` (new — image validation/resize), React 18 + Vite + Tailwind (frontend, unchanged), no new frontend dependencies (native `<input type="file">`, `FormData`).

## Global Constraints

- Upload limits: ≤ 2MB, jpg/png only (validated by actually opening the file with Pillow, not trusting the client-supplied `Content-Type` header) — violation → `AppError(400, "INVALID_FILE", "Chỉ nhận jpg/png, tối đa 2MB")`.
- Resize: `Image.thumbnail((400, 400))` — fits within 400x400 preserving aspect ratio, never crops, never upscales an already-smaller image.
- Output format is fixed per use case, not the upload's original format: employee photo → always saved as `.jpg` (JPEG); company logo → always saved as `.png` (PNG, preserves alpha for transparent-background logos).
- Storage root is a single module-level constant (`upload_service.UPLOADS_ROOT`), not hardcoded per call site — this lets tests redirect it to a temp directory via `monkeypatch`, so no test ever writes to the real `backend/uploads/` directory or needs manual cleanup.
- Auth: employee photo upload — `require_role("DIRECTOR", "HR")` (matches `POST /api/employees` and friends). `GET /api/settings` — `require_role("DIRECTOR", "HR")`. `PATCH /api/settings` and `POST /api/settings/logo` — `require_role("DIRECTOR")` only.
- `SettingsUpdate`'s JSON field `company_name` maps to the DB column `companies.name` — deliberately different names (matches API_Doc's own example payloads), map explicitly in the service layer, never via a blind `model_dump()` → `setattr` loop for that one field.
- No new ERD columns or tables — `employees.photo_url`, `companies.logo_url`, and every other `companies` column already exist.

---

### Task 1: Backend — shared upload helper, static file serving, Docker volume

**Files:**
- Create: `backend/app/services/upload_service.py`
- Modify: `backend/requirements.txt`
- Modify: `backend/app/main.py`
- Modify: `backend/.gitignore`
- Modify: `docker-compose.yml`
- Test: `backend/tests/test_upload_service.py`

**Interfaces:**
- Produces: `upload_service.UPLOADS_ROOT` (module-level `str` constant, monkeypatchable by tests); `upload_service.validate_and_save_image(file: UploadFile, relative_path: str, output_format: Literal["JPEG", "PNG"]) -> str` (consumed by Tasks 2 and 3); the `/uploads` static mount and `uploads/photos/` directory creation in `main.py` (consumed implicitly by every later task — the directory must exist before any upload is attempted).
- Consumes: nothing new (first task).

- [ ] **Step 1: Add the Pillow dependency**

Modify `backend/requirements.txt` — add a new line:

```
Pillow==10.4.0
```

Install: `cd backend && .venv312/Scripts/pip.exe install Pillow==10.4.0`

- [ ] **Step 2: Write the failing tests**

Create `backend/tests/test_upload_service.py`:

```python
from io import BytesIO

import pytest
from fastapi import UploadFile
from PIL import Image

from app.api.errors import AppError
from app.services import upload_service


def _make_image_bytes(fmt="JPEG", size=(800, 600), mode="RGB"):
    img = Image.new(mode, size, (200, 50, 50) if mode == "RGB" else (200, 50, 50, 255))
    buf = BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def _make_upload_file(content: bytes, filename: str = "test.jpg") -> UploadFile:
    return UploadFile(filename=filename, file=BytesIO(content))


@pytest.mark.asyncio
async def test_validate_and_save_image_resizes_and_saves(tmp_path, monkeypatch):
    monkeypatch.setattr(upload_service, "UPLOADS_ROOT", str(tmp_path))
    content = _make_image_bytes(fmt="JPEG", size=(1200, 900))
    file = _make_upload_file(content)

    url = await upload_service.validate_and_save_image(file, "photos/test-id.jpg", "JPEG")
    assert url == "/uploads/photos/test-id.jpg"

    saved = Image.open(tmp_path / "photos" / "test-id.jpg")
    assert saved.format == "JPEG"
    assert saved.width <= 400
    assert saved.height <= 400


@pytest.mark.asyncio
async def test_validate_and_save_image_does_not_upscale_small_images(tmp_path, monkeypatch):
    monkeypatch.setattr(upload_service, "UPLOADS_ROOT", str(tmp_path))
    content = _make_image_bytes(fmt="PNG", size=(100, 80), mode="RGBA")
    file = _make_upload_file(content, filename="small.png")

    await upload_service.validate_and_save_image(file, "logo.png", "PNG")

    saved = Image.open(tmp_path / "logo.png")
    assert saved.size == (100, 80)


@pytest.mark.asyncio
async def test_validate_and_save_image_rejects_oversized_file(tmp_path, monkeypatch):
    monkeypatch.setattr(upload_service, "UPLOADS_ROOT", str(tmp_path))
    oversized = b"x" * (2 * 1024 * 1024 + 1)
    file = _make_upload_file(oversized)

    with pytest.raises(AppError) as exc:
        await upload_service.validate_and_save_image(file, "photos/test-id.jpg", "JPEG")
    assert exc.value.code == "INVALID_FILE"


@pytest.mark.asyncio
async def test_validate_and_save_image_rejects_non_image_content(tmp_path, monkeypatch):
    monkeypatch.setattr(upload_service, "UPLOADS_ROOT", str(tmp_path))
    file = _make_upload_file(b"not an image, just plain text bytes")

    with pytest.raises(AppError) as exc:
        await upload_service.validate_and_save_image(file, "photos/test-id.jpg", "JPEG")
    assert exc.value.code == "INVALID_FILE"


@pytest.mark.asyncio
async def test_validate_and_save_image_converts_rgba_to_rgb_for_jpeg_output(tmp_path, monkeypatch):
    monkeypatch.setattr(upload_service, "UPLOADS_ROOT", str(tmp_path))
    content = _make_image_bytes(fmt="PNG", size=(500, 500), mode="RGBA")
    file = _make_upload_file(content, filename="logo-like.png")

    await upload_service.validate_and_save_image(file, "photos/test-id.jpg", "JPEG")

    saved = Image.open(tmp_path / "photos" / "test-id.jpg")
    assert saved.format == "JPEG"
    assert saved.mode == "RGB"
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_upload_service.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.services.upload_service'`.

- [ ] **Step 4: Implement `upload_service.py`**

Create `backend/app/services/upload_service.py`:

```python
import os
from io import BytesIO
from typing import Literal

from fastapi import UploadFile
from PIL import Image, UnidentifiedImageError

from app.api.errors import AppError

MAX_FILE_SIZE = 2 * 1024 * 1024  # 2MB
UPLOADS_ROOT = "uploads"


async def validate_and_save_image(file: UploadFile, relative_path: str, output_format: Literal["JPEG", "PNG"]) -> str:
    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise AppError(400, "INVALID_FILE", "Chỉ nhận jpg/png, tối đa 2MB")

    try:
        probe = Image.open(BytesIO(contents))
        probe.verify()
    except (UnidentifiedImageError, OSError):
        raise AppError(400, "INVALID_FILE", "Chỉ nhận jpg/png, tối đa 2MB")

    if probe.format not in ("JPEG", "PNG"):
        raise AppError(400, "INVALID_FILE", "Chỉ nhận jpg/png, tối đa 2MB")

    # Image.verify() leaves the image object unusable for further processing --
    # must reopen from the same bytes to actually read pixel data.
    image = Image.open(BytesIO(contents))

    if output_format == "JPEG" and image.mode not in ("RGB", "L"):
        image = image.convert("RGB")
    elif output_format == "PNG" and image.mode not in ("RGBA", "RGB", "L"):
        image = image.convert("RGBA")

    image.thumbnail((400, 400))

    full_path = os.path.join(UPLOADS_ROOT, relative_path)
    os.makedirs(os.path.dirname(full_path) or UPLOADS_ROOT, exist_ok=True)
    image.save(full_path, format=output_format)

    return f"/uploads/{relative_path}"
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_upload_service.py -v`
Expected: PASS (5/5)

- [ ] **Step 6: Wire static file serving**

Modify `backend/app/main.py` — add imports:

```python
import os

from fastapi.staticfiles import StaticFiles

from app.services.upload_service import UPLOADS_ROOT
```

(add these alongside the existing imports, in the same alphabetized-ish grouping the file already uses)

After the `app.include_router(...)` calls, add:

```python
os.makedirs(os.path.join(UPLOADS_ROOT, "photos"), exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOADS_ROOT), name="uploads")
```

- [ ] **Step 7: Add the Docker volume**

Modify `docker-compose.yml` — add `uploads_data:/app/uploads` to the `backend` service's `volumes:` list (create a `volumes:` key under `backend` if one doesn't exist yet — it currently has none, only `ports`/`depends_on`), and add `uploads_data:` to the top-level `volumes:` section alongside `pgdata`/`redis_data`:

```yaml
  backend:
    build: ./backend
    env_file: .env
    environment:
      DATABASE_URL: ${DATABASE_URL}
      TEST_DATABASE_URL: ${TEST_DATABASE_URL}
      REDIS_URL: ${REDIS_URL}
      SECRET_KEY: ${SECRET_KEY}
    volumes:
      - uploads_data:/app/uploads
    ports:
      - "8000:8000"
    depends_on:
      - postgres
      - redis
```

```yaml
volumes:
  pgdata:
  redis_data:
  uploads_data:
```

(`worker`/`scheduler` do not serve HTTP and never touch uploads — do not add the volume to them.)

- [ ] **Step 8: Gitignore the local uploads directory**

Modify `backend/.gitignore` — add a new line:

```
uploads/
```

- [ ] **Step 9: Run the full backend suite**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest --deselect tests/test_e2e_smoke.py::test_attlog_push_processed_by_real_worker_creates_attendance_record -q`
Expected: all pass, no regressions.

- [ ] **Step 10: Commit**

```bash
git add backend/app/services/upload_service.py backend/requirements.txt backend/app/main.py backend/.gitignore backend/tests/test_upload_service.py docker-compose.yml
git commit -m "feat: add shared image upload/resize service, static file serving, uploads volume"
```

---

### Task 2: Backend — Employee photo upload (`POST /api/employees/{id}/photo`)

**Files:**
- Modify: `backend/app/schemas/employee.py`
- Modify: `backend/app/services/employee_service.py`
- Modify: `backend/app/api/employees.py`
- Test: `backend/tests/test_employees.py`

**Interfaces:**
- Consumes: `upload_service.validate_and_save_image` (Task 1).
- Produces: `EmployeeOut.photo_url`; `employee_service.update_employee_photo(db, employee_id, file) -> str`; route `POST /api/employees/{id}/photo`.

- [ ] **Step 1: Write the failing tests**

`backend/tests/test_employees.py` already has these local helpers (verified by reading the file directly — use exactly these, no guessing): `async def _insert_employee(db_session, email, role="EMPLOYEE", full_name="Test User", department_id=None, is_active=True) -> str` (does **not** commit internally — caller must `await db_session.commit()` afterward) and `async def _login_as(client, db_session, email, role="HR") -> str` (returns the access token **only**, not a tuple — it calls `_insert_employee` and commits internally to create the login user itself).

Append to `backend/tests/test_employees.py` (add `from io import BytesIO` and `from PIL import Image` to the file's existing imports):

```python
def _make_test_image_bytes():
    img = Image.new("RGB", (600, 600), (10, 20, 30))
    buf = BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


@pytest.mark.asyncio
async def test_upload_employee_photo_sets_photo_url(client, db_session, tmp_path, monkeypatch):
    from app.services import upload_service
    monkeypatch.setattr(upload_service, "UPLOADS_ROOT", str(tmp_path))

    token = await _login_as(client, db_session, "director-photo1@company.com", role="DIRECTOR")
    emp_id = await _insert_employee(db_session, "photo-emp1@company.com")
    await db_session.commit()

    resp = await client.post(
        f"/api/employees/{emp_id}/photo",
        files={"photo": ("test.jpg", _make_test_image_bytes(), "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["photo_url"].startswith("/uploads/photos/")

    get_resp = await client.get(f"/api/employees/{emp_id}", headers={"Authorization": f"Bearer {token}"})
    assert get_resp.json()["data"]["photo_url"] == resp.json()["data"]["photo_url"]


@pytest.mark.asyncio
async def test_upload_employee_photo_rejects_oversized_file(client, db_session, tmp_path, monkeypatch):
    from app.services import upload_service
    monkeypatch.setattr(upload_service, "UPLOADS_ROOT", str(tmp_path))

    token = await _login_as(client, db_session, "director-photo2@company.com", role="DIRECTOR")
    emp_id = await _insert_employee(db_session, "photo-emp2@company.com")
    await db_session.commit()

    resp = await client.post(
        f"/api/employees/{emp_id}/photo",
        files={"photo": ("big.jpg", b"x" * (2 * 1024 * 1024 + 1), "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "INVALID_FILE"


@pytest.mark.asyncio
async def test_upload_employee_photo_requires_director_or_hr(client, db_session, tmp_path, monkeypatch):
    from app.services import upload_service
    monkeypatch.setattr(upload_service, "UPLOADS_ROOT", str(tmp_path))

    token = await _login_as(client, db_session, "employee-photo1@company.com", role="EMPLOYEE")
    emp_id = await _insert_employee(db_session, "photo-emp3@company.com")
    await db_session.commit()

    resp = await client.post(
        f"/api/employees/{emp_id}/photo",
        files={"photo": ("test.jpg", _make_test_image_bytes(), "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_employees.py -v -k photo`
Expected: FAIL — 404 (route doesn't exist yet) or `AttributeError`.

- [ ] **Step 3: Add `photo_url` to the schema**

Modify `backend/app/schemas/employee.py` — add to `EmployeeOut`:

```python
class EmployeeOut(BaseModel):
    id: str
    full_name: str
    email: str
    role: str
    job_title: str | None
    department: RefOut | None
    office: RefOut | None
    shift: RefOut | None
    device_user_id: str | None
    photo_url: str | None
    allow_remote: bool
    is_active: bool
```

- [ ] **Step 4: Implement the service function**

Modify `backend/app/services/employee_service.py`:

Add `"photo_url": employee.photo_url,` to `to_employee_out`'s returned dict (insert after the `device_user_id` line, matching the schema's field order).

Add the import `from app.services import upload_service` and `import uuid` if not already present at the top of the file (check first — `create_employee` likely already needs `uuid` for something, or doesn't; add only if missing).

Append:

```python
async def update_employee_photo(db: AsyncSession, employee_id: str, file: UploadFile) -> str:
    employee = await get_employee_or_404(db, employee_id)
    photo_url = await upload_service.validate_and_save_image(file, f"photos/{uuid.uuid4()}.jpg", "JPEG")
    employee.photo_url = photo_url
    employee.updated_at = datetime.now(timezone.utc)
    await db.commit()
    return photo_url
```

(add `from fastapi import UploadFile` to the imports if not already present; check the file's existing `datetime`/`timezone` import line — `update_employee` already uses `datetime.now(timezone.utc)`, so this import should already exist.)

- [ ] **Step 5: Add the route**

Modify `backend/app/api/employees.py` — change the `fastapi` import line from:

```python
from fastapi import APIRouter, Depends, Query
```

to:

```python
from fastapi import APIRouter, Depends, File, Query, UploadFile
```

Append:

```python
@router.post("/{employee_id}/photo")
async def upload_employee_photo(
    employee_id: str,
    photo: UploadFile = File(...),
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    photo_url = await employee_service.update_employee_photo(db, employee_id, photo)
    return success_response({"photo_url": photo_url})
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_employees.py -v`
Expected: PASS (all tests, including the 3 new ones)

Then run the full suite: `cd backend && .venv312/Scripts/python.exe -m pytest --deselect tests/test_e2e_smoke.py::test_attlog_push_processed_by_real_worker_creates_attendance_record -q`
Expected: all pass, no regressions.

- [ ] **Step 7: Commit**

```bash
git add backend/app/schemas/employee.py backend/app/services/employee_service.py backend/app/api/employees.py backend/tests/test_employees.py
git commit -m "feat: add POST /api/employees/{id}/photo (EMP-07)"
```

---

### Task 3: Backend — Settings (`GET`/`PATCH /api/settings`, `POST /api/settings/logo`)

**Files:**
- Create: `backend/app/schemas/settings.py`
- Create: `backend/app/services/settings_service.py`
- Create: `backend/app/api/settings.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_settings.py`

**Interfaces:**
- Consumes: `upload_service.validate_and_save_image` (Task 1).
- Produces: `settings_service.get_settings(db) -> dict`, `settings_service.update_settings(db, data) -> None`, `settings_service.update_company_logo(db, file) -> str`; router `settings_router` with `GET/PATCH /api/settings`, `POST /api/settings/logo`.

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/test_settings.py`:

```python
import uuid
from io import BytesIO

import pytest
from PIL import Image
from sqlalchemy import text

from app.core.security import hash_password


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
    return resp.json()["data"]["access_token"], emp_id


async def _insert_company(db_session, name="Test Co"):
    company_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO companies (id, name, address, timezone, gps_radius_meters, default_work_days, "
            "default_start_time, default_end_time, default_tolerance_min) "
            "VALUES (:id, :name, 'Da Nang', 'Asia/Ho_Chi_Minh', 100, '{1,2,3,4,5}', '08:30', '17:30', 10)"
        ),
        {"id": company_id, "name": name},
    )
    await db_session.commit()
    return company_id


def _make_test_image_bytes(fmt="PNG", size=(600, 600)):
    img = Image.new("RGBA" if fmt == "PNG" else "RGB", size, (10, 20, 30, 255) if fmt == "PNG" else (10, 20, 30))
    buf = BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


@pytest.mark.asyncio
async def test_get_settings_returns_company_info(client, db_session):
    await _insert_company(db_session, name="Fuwa Test Co")
    token, _ = await _login_as(client, db_session, "director-settings1@company.com")

    resp = await client.get("/api/settings", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["company_name"] == "Fuwa Test Co"
    assert data["default_start_time"] == "08:30"
    assert data["default_work_days"] == [1, 2, 3, 4, 5]


@pytest.mark.asyncio
async def test_get_settings_allows_hr(client, db_session):
    await _insert_company(db_session)
    token, _ = await _login_as(client, db_session, "hr-settings1@company.com", role="HR")

    resp = await client.get("/api/settings", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_patch_settings_updates_only_sent_fields(client, db_session):
    await _insert_company(db_session, name="Original Name")
    token, _ = await _login_as(client, db_session, "director-settings2@company.com")

    resp = await client.patch(
        "/api/settings", json={"gps_radius_meters": 250},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200

    get_resp = await client.get("/api/settings", headers={"Authorization": f"Bearer {token}"})
    data = get_resp.json()["data"]
    assert data["gps_radius_meters"] == 250
    assert data["company_name"] == "Original Name"  # untouched


@pytest.mark.asyncio
async def test_patch_settings_maps_company_name_to_name_column(client, db_session):
    await _insert_company(db_session)
    token, _ = await _login_as(client, db_session, "director-settings3@company.com")

    resp = await client.patch(
        "/api/settings", json={"company_name": "Renamed Co"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200

    row = (await db_session.execute(text("SELECT name FROM companies LIMIT 1"))).fetchone()
    assert row.name == "Renamed Co"


@pytest.mark.asyncio
async def test_patch_settings_requires_director(client, db_session):
    await _insert_company(db_session)
    token, _ = await _login_as(client, db_session, "hr-settings2@company.com", role="HR")

    resp = await client.patch(
        "/api/settings", json={"gps_radius_meters": 250},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_upload_logo_sets_logo_url(client, db_session, tmp_path, monkeypatch):
    from app.services import upload_service
    monkeypatch.setattr(upload_service, "UPLOADS_ROOT", str(tmp_path))

    await _insert_company(db_session)
    token, _ = await _login_as(client, db_session, "director-settings4@company.com")

    resp = await client.post(
        "/api/settings/logo",
        files={"logo": ("logo.png", _make_test_image_bytes(), "image/png")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["logo_url"] == "/uploads/logo.png"

    get_resp = await client.get("/api/settings", headers={"Authorization": f"Bearer {token}"})
    assert get_resp.json()["data"]["logo_url"] == "/uploads/logo.png"


@pytest.mark.asyncio
async def test_upload_logo_requires_director(client, db_session, tmp_path, monkeypatch):
    from app.services import upload_service
    monkeypatch.setattr(upload_service, "UPLOADS_ROOT", str(tmp_path))

    await _insert_company(db_session)
    token, _ = await _login_as(client, db_session, "hr-settings3@company.com", role="HR")

    resp = await client.post(
        "/api/settings/logo",
        files={"logo": ("logo.png", _make_test_image_bytes(), "image/png")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_settings.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.schemas.settings'`.

- [ ] **Step 3: Implement the schema**

Create `backend/app/schemas/settings.py`:

```python
from pydantic import BaseModel


class SettingsOut(BaseModel):
    company_name: str
    address: str | None
    timezone: str
    gps_radius_meters: int
    default_start_time: str
    default_end_time: str
    default_tolerance_minutes: int
    default_work_days: list[int]
    logo_url: str | None


class SettingsUpdate(BaseModel):
    company_name: str | None = None
    address: str | None = None
    gps_radius_meters: int | None = None
    default_start_time: str | None = None
    default_end_time: str | None = None
    default_tolerance_minutes: int | None = None
    default_work_days: list[int] | None = None
```

- [ ] **Step 4: Implement `settings_service.py`**

Create `backend/app/services/settings_service.py`:

```python
from datetime import datetime, time, timezone

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.company import Company
from app.schemas.settings import SettingsUpdate
from app.services import upload_service


def _parse_time(value: str) -> time:
    hh, mm = value.split(":")
    return time(int(hh), int(mm))


async def get_settings(db: AsyncSession) -> dict:
    company = (await db.execute(select(Company).limit(1))).scalar_one()
    return {
        "company_name": company.name,
        "address": company.address,
        "timezone": company.timezone,
        "gps_radius_meters": company.gps_radius_meters,
        "default_start_time": company.default_start_time.strftime("%H:%M"),
        "default_end_time": company.default_end_time.strftime("%H:%M"),
        "default_tolerance_minutes": company.default_tolerance_min,
        "default_work_days": company.default_work_days,
        "logo_url": company.logo_url,
    }


async def update_settings(db: AsyncSession, data: SettingsUpdate) -> None:
    company = (await db.execute(select(Company).limit(1))).scalar_one()
    updates = data.model_dump(exclude_unset=True)

    if "company_name" in updates:
        company.name = updates.pop("company_name")
    if "default_start_time" in updates:
        company.default_start_time = _parse_time(updates.pop("default_start_time"))
    if "default_end_time" in updates:
        company.default_end_time = _parse_time(updates.pop("default_end_time"))
    if "default_tolerance_minutes" in updates:
        company.default_tolerance_min = updates.pop("default_tolerance_minutes")
    for field, value in updates.items():
        setattr(company, field, value)

    company.updated_at = datetime.now(timezone.utc)
    await db.commit()


async def update_company_logo(db: AsyncSession, file: UploadFile) -> str:
    company = (await db.execute(select(Company).limit(1))).scalar_one()
    logo_url = await upload_service.validate_and_save_image(file, "logo.png", "PNG")
    company.logo_url = logo_url
    company.updated_at = datetime.now(timezone.utc)
    await db.commit()
    return logo_url
```

- [ ] **Step 5: Implement the route**

Create `backend/app/api/settings.py`:

```python
from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.deps import get_db
from app.schemas.common import success_response
from app.schemas.settings import SettingsUpdate
from app.services import settings_service

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
async def get_settings_route(
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    result = await settings_service.get_settings(db)
    return success_response(result)


@router.patch("")
async def update_settings_route(
    payload: SettingsUpdate,
    current: dict = Depends(require_role("DIRECTOR")),
    db: AsyncSession = Depends(get_db),
):
    await settings_service.update_settings(db, payload)
    return success_response({"message": "Cài đặt đã được cập nhật"})


@router.post("/logo")
async def upload_logo(
    logo: UploadFile = File(...),
    current: dict = Depends(require_role("DIRECTOR")),
    db: AsyncSession = Depends(get_db),
):
    logo_url = await settings_service.update_company_logo(db, logo)
    return success_response({"logo_url": logo_url})
```

- [ ] **Step 6: Register the router**

Modify `backend/app/main.py` — add `from app.api.settings import router as settings_router` alongside the other router imports, and `app.include_router(settings_router)` alongside the other `include_router` calls.

- [ ] **Step 7: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_settings.py -v`
Expected: PASS (8/8)

Then run the full suite: `cd backend && .venv312/Scripts/python.exe -m pytest --deselect tests/test_e2e_smoke.py::test_attlog_push_processed_by_real_worker_creates_attendance_record -q`
Expected: all pass, no regressions.

- [ ] **Step 8: Commit**

```bash
git add backend/app/schemas/settings.py backend/app/services/settings_service.py backend/app/api/settings.py backend/app/main.py backend/tests/test_settings.py
git commit -m "feat: add GET/PATCH /api/settings + POST /api/settings/logo (SET-03)"
```

---

### Task 4: Frontend — Settings page (`/settings`)

**Files:**
- Modify: `frontend/src/components/forms/Input.jsx`
- Create: `frontend/src/api/settings.js`
- Create: `frontend/src/pages/Settings.jsx`
- Modify: `frontend/src/router.jsx`
- Modify: `frontend/src/components/layout/AppShell.jsx`
- Test: `frontend/src/pages/Settings.test.jsx`

**Interfaces:**
- Consumes: `GET/PATCH /api/settings`, `POST /api/settings/logo` (Task 3).
- Produces: `Input`'s new optional `disabled` prop (backward compatible — every existing call site keeps working unchanged); `frontend/src/api/settings.js`'s exports; `Settings.jsx` default export; the `/settings` route.

- [ ] **Step 1: Add `disabled` support to `Input`**

Modify `frontend/src/components/forms/Input.jsx` — change:

```jsx
function Input({ label, placeholder, value, onChange, type = 'text', required }) {
```

to:

```jsx
function Input({ label, placeholder, value, onChange, type = 'text', required, disabled }) {
```

and change the `<input ... />` element's props from:

```jsx
      <input
        id={id}
        type={type}
        placeholder={placeholder}
        value={value}
        onChange={onChange}
        required={required}
        className="px-[12px] py-[10px] rounded-lg border border-line text-[13.5px] font-body outline-none transition-shadow duration-150 focus:border-primary focus:shadow-focus"
      />
```

to:

```jsx
      <input
        id={id}
        type={type}
        placeholder={placeholder}
        value={value}
        onChange={onChange}
        required={required}
        disabled={disabled}
        className="px-[12px] py-[10px] rounded-lg border border-line text-[13.5px] font-body outline-none transition-shadow duration-150 focus:border-primary focus:shadow-focus disabled:bg-surface-sunken disabled:text-ink-400"
      />
```

- [ ] **Step 2: Write the failing test**

Create `frontend/src/pages/Settings.test.jsx`:

Note: unlike `Kiosk.test.jsx`, do NOT `vi.mock('../store/authStore', ...)` — `useAuthStore` is a plain Zustand store (re-evaluated on every render, not an import-time-frozen singleton like `router.jsx`'s `createBrowserRouter`), so the established, simpler pattern already used in `Devices.test.jsx`/`Employees.test.jsx` is to import the REAL store and call `useAuthStore.setState(...)` directly — no module mocking needed, and different tests in the same file can freely set different roles.

```jsx
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Settings from './Settings';
import { useAuthStore } from '../store/authStore';

vi.mock('../api/settings', () => ({
  getSettings: vi.fn(),
  updateSettings: vi.fn(),
  uploadCompanyLogo: vi.fn(),
}));

import { getSettings, updateSettings, uploadCompanyLogo } from '../api/settings';

const SAMPLE_SETTINGS = {
  company_name: 'Fuwa Co', address: 'Da Nang', timezone: 'Asia/Ho_Chi_Minh',
  gps_radius_meters: 100, default_start_time: '08:30', default_end_time: '17:30',
  default_tolerance_minutes: 10, default_work_days: [1, 2, 3, 4, 5], logo_url: null,
};

describe('Settings', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    useAuthStore.setState({ user: { id: '1', full_name: 'Director A', role: 'DIRECTOR' }, accessToken: 'tok' });
    getSettings.mockResolvedValue(SAMPLE_SETTINGS);
  });

  it('loads and displays current settings', async () => {
    render(<Settings />);
    expect(await screen.findByDisplayValue('Fuwa Co')).toBeInTheDocument();
    expect(screen.getByDisplayValue('100')).toBeInTheDocument();
  });

  it('submits only the changed fields', async () => {
    updateSettings.mockResolvedValue({});
    render(<Settings />);
    await screen.findByDisplayValue('Fuwa Co');

    fireEvent.change(screen.getByLabelText('Bán kính GPS (m)'), { target: { value: '250' } });
    fireEvent.click(screen.getByRole('button', { name: 'Lưu thay đổi' }));

    await waitFor(() => {
      expect(updateSettings).toHaveBeenCalledWith({ gps_radius_meters: 250 });
    });
  });

  it('uploads a new logo', async () => {
    uploadCompanyLogo.mockResolvedValue({ logo_url: '/uploads/logo.png' });
    render(<Settings />);
    await screen.findByDisplayValue('Fuwa Co');

    const file = new File(['fake'], 'logo.png', { type: 'image/png' });
    const input = document.querySelector('input[type="file"]');
    fireEvent.change(input, { target: { files: [file] } });

    await waitFor(() => {
      expect(uploadCompanyLogo).toHaveBeenCalledWith(file);
    });
  });

  it('renders fields as disabled and hides save/upload controls for HR', async () => {
    useAuthStore.setState({ user: { id: '2', full_name: 'HR B', role: 'HR' }, accessToken: 'tok' });
    render(<Settings />);
    await screen.findByDisplayValue('Fuwa Co');

    expect(screen.getByLabelText('Tên công ty')).toBeDisabled();
    expect(screen.queryByRole('button', { name: 'Lưu thay đổi' })).not.toBeInTheDocument();
    expect(screen.queryByText('Đổi logo')).not.toBeInTheDocument();
  });
});
```

- [ ] **Step 3: Run test to verify it fails**

Run: `cd frontend && npm test -- --run Settings`
Expected: FAIL — cannot find module `./Settings` (and `../api/settings`).

- [ ] **Step 4: Implement `api/settings.js`**

Create `frontend/src/api/settings.js`:

```js
import { api } from './client';

export async function getSettings() {
  const { data } = await api.get('/api/settings');
  return data.data;
}

export async function updateSettings(payload) {
  const { data } = await api.patch('/api/settings', payload);
  return data.data;
}

export async function uploadCompanyLogo(file) {
  const formData = new FormData();
  formData.append('logo', file);
  const { data } = await api.post('/api/settings/logo', formData);
  return data.data;
}
```

- [ ] **Step 5: Implement `Settings.jsx`**

Create `frontend/src/pages/Settings.jsx`:

```jsx
import { useState, useEffect } from 'react';
import Input from '../components/forms/Input';
import Button from '../components/forms/Button';
import DayChip from '../components/forms/DayChip';
import { useAuthStore } from '../store/authStore';
import { getSettings, updateSettings, uploadCompanyLogo } from '../api/settings';

const WEEKDAY_LABELS = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'];
const FIELD_KEYS = [
  'company_name', 'address', 'gps_radius_meters',
  'default_start_time', 'default_end_time', 'default_tolerance_minutes', 'default_work_days',
];

function Settings() {
  const currentRole = useAuthStore((s) => s.user?.role);
  const canEdit = currentRole === 'DIRECTOR';

  const [original, setOriginal] = useState(null);
  const [form, setForm] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [saveError, setSaveError] = useState('');
  const [saveMessage, setSaveMessage] = useState('');
  const [logoError, setLogoError] = useState('');

  useEffect(() => {
    getSettings()
      .then((data) => {
        setOriginal(data);
        setForm(data);
      })
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được cài đặt'))
      .finally(() => setLoading(false));
  }, []);

  function toggleDay(day) {
    setForm((f) => ({
      ...f,
      default_work_days: f.default_work_days.includes(day)
        ? f.default_work_days.filter((d) => d !== day)
        : [...f.default_work_days, day].sort(),
    }));
  }

  async function submit() {
    setSaveError('');
    setSaveMessage('');
    const changed = {};
    for (const key of FIELD_KEYS) {
      const same = key === 'default_work_days'
        ? JSON.stringify(form[key]) === JSON.stringify(original[key])
        : form[key] === original[key];
      if (!same) changed[key] = form[key];
    }
    if (Object.keys(changed).length === 0) return;
    try {
      await updateSettings(changed);
      setOriginal({ ...original, ...changed });
      setSaveMessage('Đã lưu cài đặt');
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không lưu được cài đặt');
    }
  }

  async function handleLogoUpload(e) {
    const file = e.target.files[0];
    if (!file) return;
    setLogoError('');
    try {
      const result = await uploadCompanyLogo(file);
      setOriginal((o) => ({ ...o, logo_url: result.logo_url }));
      setForm((f) => ({ ...f, logo_url: result.logo_url }));
    } catch (err) {
      setLogoError(err.response?.data?.error?.message || 'Không tải lên được logo');
    }
  }

  if (loading || !form) return <div className="text-sm text-ink-400">Đang tải...</div>;
  if (error) return <div className="text-sm text-danger">{error}</div>;

  return (
    <div>
      <div className="text-[22px] font-extrabold font-display mb-5">Cài đặt</div>

      <div className="bg-white border border-line rounded-xl p-5 mb-4">
        <div className="text-[15.5px] font-bold mb-4">Thông tin công ty</div>

        <div className="flex items-center gap-4 mb-4">
          {form.logo_url ? (
            <img src={form.logo_url} alt="Logo" className="w-16 h-16 rounded-xl object-cover border border-line" />
          ) : (
            <div className="w-16 h-16 rounded-xl bg-surface-sunken flex items-center justify-center text-xs text-ink-400">Logo</div>
          )}
          {canEdit && (
            <label className="text-[13px] font-semibold text-primary cursor-pointer">
              Đổi logo
              <input type="file" accept="image/jpeg,image/png" onChange={handleLogoUpload} className="hidden" />
            </label>
          )}
        </div>
        {logoError && <div className="text-[13px] text-danger mb-3">{logoError}</div>}

        <div className="grid grid-cols-2 gap-3.5 mb-3.5">
          <Input label="Tên công ty" value={form.company_name} onChange={(e) => setForm({ ...form, company_name: e.target.value })} disabled={!canEdit} />
          <Input label="Địa chỉ" value={form.address || ''} onChange={(e) => setForm({ ...form, address: e.target.value })} disabled={!canEdit} />
          <Input label="Bán kính GPS (m)" type="number" value={form.gps_radius_meters} onChange={(e) => setForm({ ...form, gps_radius_meters: Number(e.target.value) })} disabled={!canEdit} />
          <Input label="Giờ vào mặc định" value={form.default_start_time} onChange={(e) => setForm({ ...form, default_start_time: e.target.value })} disabled={!canEdit} />
          <Input label="Giờ ra mặc định" value={form.default_end_time} onChange={(e) => setForm({ ...form, default_end_time: e.target.value })} disabled={!canEdit} />
          <Input label="Số phút cho phép trễ" type="number" value={form.default_tolerance_minutes} onChange={(e) => setForm({ ...form, default_tolerance_minutes: Number(e.target.value) })} disabled={!canEdit} />
        </div>

        <div className="mb-4">
          <div className="text-[12.5px] text-ink-400 mb-2 font-semibold">Ngày làm việc mặc định</div>
          <div className="flex gap-2">
            {WEEKDAY_LABELS.map((label, i) => (
              <DayChip
                key={label}
                label={label}
                active={form.default_work_days.includes(i + 1)}
                onClick={canEdit ? () => toggleDay(i + 1) : undefined}
              />
            ))}
          </div>
        </div>

        {canEdit && <Button variant="primary" onClick={submit}>Lưu thay đổi</Button>}
        {saveError && <div className="text-[13px] text-danger mt-3">{saveError}</div>}
        {saveMessage && <div className="text-[13px] text-success mt-3">{saveMessage}</div>}
      </div>
    </div>
  );
}

export default Settings;
```

- [ ] **Step 6: Wire routing and sidebar**

Modify `frontend/src/router.jsx` — add `import Settings from './pages/Settings';` alongside the other page imports, and add `{ path: '/settings', element: <Settings /> }` to `AppShell`'s `children` array, after the `/reports` entry.

Modify `frontend/src/components/layout/AppShell.jsx` — add `Settings as SettingsIcon` to the `lucide-react` import line (name collision with the page component `Settings.jsx` — alias it):

```js
import { LayoutDashboard, CalendarDays, ClipboardList, Users, Building2, Cpu, FileSpreadsheet, Settings as SettingsIcon, LogOut } from 'lucide-react';
```

and add to `NAV_ITEMS`, after the `/reports` entry:

```js
{ id: '/settings', label: 'Cài đặt', icon: SettingsIcon },
```

- [ ] **Step 7: Run tests to verify they pass**

Run: `cd frontend && npm test -- --run Settings`
Expected: PASS (4/4)

Then run the full frontend suite: `cd frontend && npm test -- --run`
Expected: all pass, no regressions (the `Input` component's new `disabled` prop is additive — confirm every existing `Input.test.jsx` and every page test using `Input` still passes unchanged).

- [ ] **Step 8: Commit**

```bash
git add frontend/src/components/forms/Input.jsx frontend/src/api/settings.js frontend/src/pages/Settings.jsx frontend/src/pages/Settings.test.jsx frontend/src/router.jsx frontend/src/components/layout/AppShell.jsx
git commit -m "feat: add Settings page (view/edit company info, logo upload)"
```

---

### Task 5: Frontend — Employee photo upload (Employees page)

**Files:**
- Modify: `frontend/src/api/employees.js`
- Modify: `frontend/src/pages/Employees.jsx`
- Test: `frontend/src/pages/Employees.test.jsx`

**Interfaces:**
- Consumes: `POST /api/employees/{id}/photo` (Task 2).
- Produces: `uploadEmployeePhoto(id, file)` in `frontend/src/api/employees.js`; a photo-upload control in the edit modal + thumbnail column in the employee table.

- [ ] **Step 1: Note the existing `Employees.test.jsx` conventions**

Already read directly (use exactly this, no guessing): `vi.mock('../api/employees', () => ({ getEmployees: vi.fn(), createEmployee: vi.fn(), updateEmployee: vi.fn(), deleteEmployee: vi.fn(), resetEmployeePassword: vi.fn() }))`, with `import { getEmployees, createEmployee } from '../api/employees';` below it. The shared `beforeEach` seeds exactly one employee via `getEmployees.mockResolvedValue({ employees: [{ id: 'e1', full_name: 'Nguyen Van A', ... }], meta: {...} })`. There is no existing test yet for the "Sửa" (edit) button, but the production code already renders one per row (`onClick={() => openEdit(e)}`, text "Sửa").

- [ ] **Step 2: Write the failing test**

Modify `frontend/src/pages/Employees.test.jsx`: add `uploadEmployeePhoto: vi.fn()` to the existing `vi.mock('../api/employees', ...)` factory (alongside the 5 already there), and add `uploadEmployeePhoto` to the existing `import { getEmployees, createEmployee } from '../api/employees';` line. Then append one test to the existing `describe('Employees', ...)` block:

```jsx
it('uploads a photo for an existing employee from the edit modal', async () => {
  uploadEmployeePhoto.mockResolvedValue({ photo_url: '/uploads/photos/abc.jpg' });
  render(<Employees />);
  await screen.findByText('Nguyen Van A');

  fireEvent.click(screen.getByText('Sửa'));
  const file = new File(['fake'], 'photo.jpg', { type: 'image/jpeg' });
  const input = document.querySelector('input[type="file"]');
  fireEvent.change(input, { target: { files: [file] } });

  await waitFor(() => {
    expect(uploadEmployeePhoto).toHaveBeenCalledWith('e1', file);
  });
});
```

Fill in the two `/* ... */` placeholders using the actual employee fixture already defined in this file's `beforeEach` — do not invent new fixture data.

- [ ] **Step 3: Run test to verify it fails**

Run: `cd frontend && npm test -- --run Employees`
Expected: FAIL — no file input exists in the edit modal yet.

- [ ] **Step 4: Add the API function**

Modify `frontend/src/api/employees.js` — append:

```js
export async function uploadEmployeePhoto(id, file) {
  const formData = new FormData();
  formData.append('photo', file);
  const { data } = await api.post(`/api/employees/${id}/photo`, formData);
  return data.data;
}
```

- [ ] **Step 5: Add the upload control and thumbnail**

Modify `frontend/src/pages/Employees.jsx`:

Add `uploadEmployeePhoto` to the existing `import { createEmployee, updateEmployee, deleteEmployee, resetEmployeePassword } from '../api/employees';` line.

Add state near the other modal state:

```js
const [photoError, setPhotoError] = useState('');
```

Add a handler:

```js
async function handlePhotoUpload(e) {
  const file = e.target.files[0];
  if (!file || !editingId) return;
  setPhotoError('');
  try {
    const result = await uploadEmployeePhoto(editingId, file);
    setForm((f) => ({ ...f, photo_url: result.photo_url }));
    refetch();
  } catch (err) {
    setPhotoError(err.response?.data?.error?.message || 'Không tải lên được ảnh');
  }
}
```

In `openEdit`, add `photo_url: emp.photo_url || ''` to the `setForm({...})` call's object.

Add a thumbnail column to the `Table`'s `columns` array, as the first entry (before `full_name`):

```jsx
{
  key: 'photo',
  label: '',
  width: '48px',
  render: (e) => (
    e.photo_url
      ? <img src={e.photo_url} alt="" className="w-8 h-8 rounded-full object-cover" />
      : <div className="w-8 h-8 rounded-full bg-surface-sunken" />
  ),
},
```

Inside the edit modal's JSX, only when `editingId` is set (photo upload needs an existing employee id — cannot upload during creation), add after the `full_name` `Input`:

```jsx
{editingId && (
  <div className="col-span-2 flex items-center gap-3">
    {form.photo_url ? (
      <img src={form.photo_url} alt="" className="w-12 h-12 rounded-full object-cover border border-line" />
    ) : (
      <div className="w-12 h-12 rounded-full bg-surface-sunken" />
    )}
    <label className="text-[13px] font-semibold text-primary cursor-pointer">
      Đổi ảnh đại diện
      <input type="file" accept="image/jpeg,image/png" onChange={handlePhotoUpload} className="hidden" />
    </label>
  </div>
)}
```

Render `photoError` near `saveError` at the bottom of the modal:

```jsx
{photoError && <div className="text-[13px] text-danger mt-2">{photoError}</div>}
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `cd frontend && npm test -- --run Employees`
Expected: PASS (all tests, including the new one)

Then run the full frontend suite: `cd frontend && npm test -- --run`
Expected: all pass, no regressions.

- [ ] **Step 7: Commit**

```bash
git add frontend/src/api/employees.js frontend/src/pages/Employees.jsx frontend/src/pages/Employees.test.jsx
git commit -m "feat: add employee photo upload to Employees page (EMP-07)"
```

---

After all 5 tasks: dispatch the final whole-branch review (per `superpowers:subagent-driven-development`), covering cross-task concerns such as — does the shared `upload_service.validate_and_save_image` behave identically for both call sites (same size/format enforcement, no drift between the employee-photo and logo code paths)? Does the Docker volume actually get created/mounted correctly on a fresh `docker compose up` (not just "the YAML looks right")? Does `Settings.jsx`'s HR-disabled-fields behavior actually match the backend's `require_role("DIRECTOR")` gate on `PATCH`/`logo` (a HR user should never be able to trigger a request that the backend would reject anyway — UI should prevent it, not just let it fail)? Then `superpowers:finishing-a-development-branch` (merge locally, keep the branch — per established preference).
