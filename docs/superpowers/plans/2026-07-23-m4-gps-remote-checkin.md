# M4 — GPS Remote Check-in + Finalize Daily Attendance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let employees self-check-in/out via GPS from a browser (`POST /api/attendance/remote-checkin`), and automatically close out each day's unfinished attendance records at 23:59 Vietnam time (`finalize_daily_attendance` RQ Scheduler job), plus a minimal frontend page so the feature is actually usable.

**Architecture:** Pure addition to the existing FastAPI async backend + RQ job infrastructure. `remote_checkin()` mirrors `process_device_event.py`'s checkin/checkout-toggle + overnight-lookback + race-safe-upsert pattern, but written natively in async (the job uses a sync `SyncSessionLocal`, the API uses `AsyncSession` — different session APIs, not directly shareable). `finalize_daily_attendance` is a new sync job mirroring the same file's structure, registered via `rq-scheduler` (new dependency) on a fixed UTC cron string (Vietnam has no DST, so 23:59 VN = 16:59 UTC always). Frontend: one standalone route outside `AppShell` (EMPLOYEE shouldn't see the 6-page admin sidebar).

**Tech Stack:** Same as M1-M3 backend (Python 3.12, FastAPI, SQLAlchemy 2.0 async, pytest + real Postgres) plus `rq-scheduler` (new). Frontend: same as M3-frontend (React 18, Vite, Tailwind, Vitest — reuses `frontend/src/lib/time.js` from the M3-frontend whole-branch-review fix).

## Global Constraints

- `POST /api/attendance/remote-checkin` request/response contract is fixed by `docs/API_Doc_Fuwa_AMS_v1.0.md` §4.3 — do not deviate from field names.
- Auth: any authenticated role (`Depends(get_current_employee)`, not `require_role(...)`) — `allow_remote` is a business-logic check inside the service, not a route-level role gate (EMPLOYEE is exactly who needs this endpoint).
- No `audit_logs` row for remote check-in — it's the employee acting on their own record, not an admin editing someone else's (unlike `PATCH`/`POST /manual`, which do write audit logs).
- Vietnam has no DST — every fixed-offset UTC+7 conversion in this plan (cron string, day-boundary) is exact arithmetic, never approximate.
- `rq-scheduler`'s exact API (method names on `Scheduler`, how `cron()`/`get_jobs()` work) is written here from general knowledge, not a verified install — Task 4's implementer must verify the actual installed library's behavior empirically (read its source/docstrings after `pip install`) before trusting this plan's exact method calls, and report back if anything differs.
- No placeholder code, no TODO comments — every task ships working, tested code.

---

# File Structure

```
backend/
  app/
    schemas/
      attendance.py                      # MODIFIED — adds RemoteCheckinRequest
    services/
      attendance_service.py              # MODIFIED — adds haversine_distance_meters, resolve_gps_radius, remote_checkin
    api/
      attendance.py                      # MODIFIED — adds POST /remote-checkin
    jobs/
      finalize_daily_attendance.py       # NEW
      scheduler_registration.py          # NEW
  requirements.txt                       # MODIFIED — adds rq-scheduler
  tests/
    test_attendance.py                   # MODIFIED — GPS math + remote-checkin endpoint tests
    test_finalize_daily_attendance.py    # NEW
    test_scheduler_registration.py       # NEW
docker-compose.yml                       # MODIFIED — adds `scheduler` service

frontend/
  src/
    api/
      attendance.js                      # MODIFIED — adds postRemoteCheckin
    pages/
      RemoteCheckin.jsx                  # NEW
      RemoteCheckin.test.jsx             # NEW
    router.jsx                           # MODIFIED — adds /remote-checkin outside AppShell
```

---

# Task 1: GPS math helpers + request schema

**Files:**
- Modify: `backend/app/services/attendance_service.py` (append)
- Modify: `backend/app/schemas/attendance.py` (append)
- Test: `backend/tests/test_attendance.py` (append)

**Interfaces:**
- Produces: `app.services.attendance_service.haversine_distance_meters(lat1, lng1, lat2, lng2) -> float` — great-circle distance in meters between two coordinates.
- Produces: `app.services.attendance_service.resolve_gps_radius(office, company) -> int` — `office.gps_radius_meters` if set, else `company.gps_radius_meters`.
- Produces: `app.schemas.attendance.RemoteCheckinRequest {latitude: float, longitude: float, accuracy: float | None}`.
- **Consumed by Task 2.**

- [ ] **Step 1: Write the failing tests — append to `backend/tests/test_attendance.py`**

```python
from types import SimpleNamespace

from pydantic import ValidationError

from app.schemas.attendance import RemoteCheckinRequest


def test_haversine_distance_zero_for_same_point():
    assert attendance_service.haversine_distance_meters(16.0678, 108.2208, 16.0678, 108.2208) == 0


def test_haversine_distance_approximately_correct_for_known_separation():
    # ~0.001 degree latitude difference is ~111.32 meters at any longitude.
    distance = attendance_service.haversine_distance_meters(16.0678, 108.2208, 16.0688, 108.2208)
    assert 105 < distance < 115


def test_resolve_gps_radius_uses_office_radius_when_set():
    office = SimpleNamespace(gps_radius_meters=150)
    company = SimpleNamespace(gps_radius_meters=100)
    assert attendance_service.resolve_gps_radius(office, company) == 150


def test_resolve_gps_radius_falls_back_to_company_when_office_radius_is_null():
    office = SimpleNamespace(gps_radius_meters=None)
    company = SimpleNamespace(gps_radius_meters=100)
    assert attendance_service.resolve_gps_radius(office, company) == 100


def test_remote_checkin_request_requires_latitude_and_longitude():
    with pytest.raises(ValidationError):
        RemoteCheckinRequest(accuracy=10.0)
```

Add `from app.services import attendance_service` at the top of the test file if not already imported (check first — it likely already is, since existing tests reference `attendance_service.VN_TZ` etc.).

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_attendance.py -k "haversine or resolve_gps or remote_checkin_request" -v`
Expected: FAIL — `AttributeError: module 'app.services.attendance_service' has no attribute 'haversine_distance_meters'`

- [ ] **Step 3: Append to `backend/app/services/attendance_service.py`** — add `import math` as a new top-level import

```python
import math


def haversine_distance_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    earth_radius_m = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return earth_radius_m * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def resolve_gps_radius(office, company) -> int:
    return office.gps_radius_meters if office.gps_radius_meters is not None else company.gps_radius_meters
```

- [ ] **Step 4: Append to `backend/app/schemas/attendance.py`**

```python
class RemoteCheckinRequest(BaseModel):
    latitude: float
    longitude: float
    accuracy: float | None = None
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_attendance.py -k "haversine or resolve_gps or remote_checkin_request" -v`
Expected: 5 passed

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/attendance_service.py backend/app/schemas/attendance.py backend/tests/test_attendance.py
git commit -m "feat: add Haversine distance + GPS radius resolution helpers"
```

---

# Task 2: `POST /api/attendance/remote-checkin`

**Files:**
- Modify: `backend/app/services/attendance_service.py` (append)
- Modify: `backend/app/api/attendance.py` (append route)
- Modify: `backend/tests/test_attendance.py` (append helpers + tests)

**Interfaces:**
- Consumes: `haversine_distance_meters`, `resolve_gps_radius` (Task 1), `calculate_status` (M2 Task 9, already in this file).
- Produces: `app.services.attendance_service.remote_checkin(db, employee_id, latitude, longitude, accuracy, now=None) -> dict` — raises `AppError(403, "REMOTE_NOT_ALLOWED", ...)`, `AppError(404, "OFFICE_NOT_ASSIGNED", ...)`, `AppError(403, "LOCATION_TOO_FAR", ..., details={distance_meters, limit_meters})`, `AppError(409, "ALREADY_CHECKED_OUT", ...)`. `now` is a **test-only seam** (defaults to real UTC time) — the API route never passes it; a real client cannot fake their check-in time through this parameter, since it's not part of `RemoteCheckinRequest`/the HTTP contract at all.

- [ ] **Step 1: Write the failing tests — append to `backend/tests/test_attendance.py`**

First, extend the existing `_insert_shift` helper with an `is_overnight` parameter (additive, non-breaking — every existing call site keeps working since it has a default):

```python
async def _insert_shift(db_session, working_days="{1,2,3,4,5,6,7}", start="00:00", end="23:59", tolerance=600, is_overnight=False):
    shift_id = str(uuid.uuid4())
    start_time = datetime.strptime(start, "%H:%M").time()
    end_time = datetime.strptime(end, "%H:%M").time()
    wd_list = [int(d) for d in working_days.strip("{}").split(",") if d]
    await db_session.execute(
        text(
            "INSERT INTO shifts (id, name, start_time, end_time, tolerance_minutes, working_days, is_overnight) "
            "VALUES (:id, 'Test Shift', :start, :end, :tol, :wd, :overnight)"
        ),
        {"id": shift_id, "start": start_time, "end": end_time, "tol": tolerance, "wd": wd_list, "overnight": is_overnight},
    )
    await db_session.commit()
    return shift_id
```

(This replaces the existing `_insert_shift` definition in place — same function name, one new parameter and one new column in the INSERT.)

Then add new helpers and tests:

```python
async def _insert_company(db_session, gps_radius_meters=100):
    company_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO companies (id, name, timezone, gps_radius_meters, default_work_days, "
            "default_start_time, default_end_time, default_tolerance_min) "
            "VALUES (:id, 'Test Co', 'Asia/Ho_Chi_Minh', :radius, '{1,2,3,4,5}', '08:30', '17:30', 10)"
        ),
        {"id": company_id, "radius": gps_radius_meters},
    )
    await db_session.commit()
    return company_id


async def _insert_office(db_session, latitude=16.0678, longitude=108.2208, gps_radius_meters=None):
    office_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO offices (id, name, latitude, longitude, gps_radius_meters, is_active) "
            "VALUES (:id, 'Test Office', :lat, :lng, :radius, true)"
        ),
        {"id": office_id, "lat": latitude, "lng": longitude, "radius": gps_radius_meters},
    )
    await db_session.commit()
    return office_id


async def _insert_remote_employee(db_session, shift_id, office_id, full_name="Remote Emp", allow_remote=True):
    emp_id = str(uuid.uuid4())
    email = f"{uuid.uuid4().hex[:8]}@company.com"
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, office_id, allow_remote, is_active) "
            "VALUES (:id, :name, :email, :hash, 'EMPLOYEE', :shift_id, :office_id, :remote, true)"
        ),
        {"id": emp_id, "name": full_name, "email": email, "hash": hash_password("Secret@123"),
         "shift_id": shift_id, "office_id": office_id, "remote": allow_remote},
    )
    await db_session.commit()
    return emp_id, email


async def _login_remote_employee(client, email):
    resp = await client.post("/api/auth/login", json={"email": email, "password": "Secret@123"})
    return resp.json()["data"]["access_token"]


@pytest.mark.asyncio
async def test_remote_checkin_creates_record_within_radius(client, db_session):
    await _insert_company(db_session, gps_radius_meters=100)
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    office_id = await _insert_office(db_session, latitude=16.0678, longitude=108.2208)
    _, email = await _insert_remote_employee(db_session, shift_id, office_id)
    token = await _login_remote_employee(client, email)

    response = await client.post(
        "/api/attendance/remote-checkin",
        json={"latitude": 16.0678, "longitude": 108.2208, "accuracy": 10.0},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["action"] == "check_in"
    assert body["check_in_time"] is not None
    assert body["check_out_time"] is None
    assert body["distance_meters"] == 0
    assert body["office"] == "Test Office"


@pytest.mark.asyncio
async def test_remote_checkin_second_call_checks_out(client, db_session):
    await _insert_company(db_session)
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    office_id = await _insert_office(db_session)
    _, email = await _insert_remote_employee(db_session, shift_id, office_id)
    token = await _login_remote_employee(client, email)
    headers = {"Authorization": f"Bearer {token}"}
    payload = {"latitude": 16.0678, "longitude": 108.2208}

    await client.post("/api/attendance/remote-checkin", json=payload, headers=headers)
    response = await client.post("/api/attendance/remote-checkin", json=payload, headers=headers)

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["action"] == "check_out"
    assert body["check_out_time"] is not None


@pytest.mark.asyncio
async def test_remote_checkin_third_call_returns_409(client, db_session):
    await _insert_company(db_session)
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    office_id = await _insert_office(db_session)
    _, email = await _insert_remote_employee(db_session, shift_id, office_id)
    token = await _login_remote_employee(client, email)
    headers = {"Authorization": f"Bearer {token}"}
    payload = {"latitude": 16.0678, "longitude": 108.2208}

    await client.post("/api/attendance/remote-checkin", json=payload, headers=headers)
    await client.post("/api/attendance/remote-checkin", json=payload, headers=headers)
    response = await client.post("/api/attendance/remote-checkin", json=payload, headers=headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "ALREADY_CHECKED_OUT"


@pytest.mark.asyncio
async def test_remote_checkin_rejects_when_allow_remote_false(client, db_session):
    await _insert_company(db_session)
    shift_id = await _insert_shift(db_session)
    office_id = await _insert_office(db_session)
    _, email = await _insert_remote_employee(db_session, shift_id, office_id, allow_remote=False)
    token = await _login_remote_employee(client, email)

    response = await client.post(
        "/api/attendance/remote-checkin",
        json={"latitude": 16.0678, "longitude": 108.2208},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "REMOTE_NOT_ALLOWED"


@pytest.mark.asyncio
async def test_remote_checkin_rejects_location_too_far(client, db_session):
    await _insert_company(db_session, gps_radius_meters=100)
    shift_id = await _insert_shift(db_session)
    office_id = await _insert_office(db_session, latitude=16.0678, longitude=108.2208, gps_radius_meters=100)
    _, email = await _insert_remote_employee(db_session, shift_id, office_id)
    token = await _login_remote_employee(client, email)

    # ~0.01 degree latitude difference is ~1113m away — well outside a 100m radius.
    response = await client.post(
        "/api/attendance/remote-checkin",
        json={"latitude": 16.0778, "longitude": 108.2208},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
    body = response.json()["error"]
    assert body["code"] == "LOCATION_TOO_FAR"
    assert body["details"]["limit_meters"] == 100


@pytest.mark.asyncio
async def test_remote_checkin_rejects_when_no_office_assigned(client, db_session):
    await _insert_company(db_session)
    shift_id = await _insert_shift(db_session)
    _, email = await _insert_remote_employee(db_session, shift_id, office_id=None)
    token = await _login_remote_employee(client, email)

    response = await client.post(
        "/api/attendance/remote-checkin",
        json={"latitude": 16.0678, "longitude": 108.2208},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "OFFICE_NOT_ASSIGNED"


@pytest.mark.asyncio
async def test_remote_checkin_overnight_checkout_updates_previous_day_record(client, db_session):
    # Calls the service function directly (bypassing the HTTP layer) because remote_checkin
    # always uses real wall-clock time for check-in/check-out via the API — there is no way
    # to make two live HTTP calls land on different calendar days within a fast test. `now`
    # is a test-only seam (see this task's Interfaces note); the route never passes it.
    await _insert_company(db_session)
    shift_id = await _insert_shift(db_session, start="20:00", end="08:00", tolerance=15, is_overnight=True)
    office_id = await _insert_office(db_session)
    emp_id, _ = await _insert_remote_employee(db_session, shift_id, office_id)

    checkin_at = datetime(2026, 7, 20, 13, 5, tzinfo=timezone.utc)  # 20:05 VN on 2026-07-20
    checkout_at = datetime(2026, 7, 21, 0, 50, tzinfo=timezone.utc)  # 07:50 VN on 2026-07-21

    await attendance_service.remote_checkin(db_session, emp_id, 16.0678, 108.2208, None, now=checkin_at)
    result = await attendance_service.remote_checkin(db_session, emp_id, 16.0678, 108.2208, None, now=checkout_at)

    assert result["action"] == "check_out"
    rows = (await db_session.execute(
        text("SELECT date FROM attendance_records WHERE employee_id = :id"), {"id": emp_id}
    )).fetchall()
    assert len(rows) == 1
    assert rows[0].date == date(2026, 7, 20)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_attendance.py -k remote_checkin -v`
Expected: FAIL — `404 Not Found` (route doesn't exist) for the HTTP tests, `AttributeError` for the direct-call overnight test

- [ ] **Step 3: Append to `backend/app/services/attendance_service.py`** — update the existing import block to add `Company` and `Office`:

```python
from app.models.company import Company
from app.models.office import Office
```

Then append:

```python
async def _find_attendance_record(db: AsyncSession, employee_id: str, shift_id: str, record_date: date) -> AttendanceRecord | None:
    result = await db.execute(
        select(AttendanceRecord).where(
            AttendanceRecord.employee_id == employee_id,
            AttendanceRecord.shift_id == shift_id,
            AttendanceRecord.date == record_date,
        )
    )
    return result.scalar_one_or_none()


async def remote_checkin(
    db: AsyncSession,
    employee_id: str,
    latitude: float,
    longitude: float,
    accuracy: float | None,
    now: datetime | None = None,
) -> dict:
    now = now or datetime.now(timezone.utc)

    employee = await db.get(Employee, employee_id)
    if not employee.allow_remote:
        raise AppError(403, "REMOTE_NOT_ALLOWED", "Tài khoản này không được phép chấm công remote")
    if employee.office_id is None:
        raise AppError(404, "OFFICE_NOT_ASSIGNED", "Nhân viên chưa được gán cơ sở")

    office = await db.get(Office, employee.office_id)
    company = (await db.execute(select(Company).limit(1))).scalar_one()
    radius = resolve_gps_radius(office, company)
    distance = haversine_distance_meters(latitude, longitude, float(office.latitude), float(office.longitude))
    if distance > radius:
        raise AppError(
            403, "LOCATION_TOO_FAR", f"Vị trí cách cơ sở {round(distance)}m, giới hạn {radius}m",
            {"distance_meters": round(distance), "limit_meters": radius},
        )

    shift = await db.get(Shift, employee.shift_id)
    today = now.astimezone(VN_TZ).date()

    record = await _find_attendance_record(db, employee.id, shift.id, today)
    if record is None and shift.is_overnight:
        prev_day = today - timedelta(days=1)
        prev_record = await _find_attendance_record(db, employee.id, shift.id, prev_day)
        if prev_record is not None:
            record = prev_record
            today = prev_day

    is_new = record is None
    if is_new:
        record = AttendanceRecord(
            id=uuid.uuid4(), employee_id=employee.id, shift_id=shift.id, date=today,
            check_in_time=now, type="remote", status=calculate_status(now, None, today, shift),
            check_in_lat=latitude, check_in_lng=longitude, check_in_accuracy=accuracy,
            created_at=now, updated_at=now,
        )
        db.add(record)
        action = "check_in"
    elif record.check_out_time is None:
        record.check_out_time = now
        record.status = calculate_status(record.check_in_time, record.check_out_time, record.date, shift)
        record.updated_at = now
        action = "check_out"
    else:
        raise AppError(409, "ALREADY_CHECKED_OUT", "Đã check-out trong ca hôm nay")

    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        if not is_new:
            raise
        existing = await _find_attendance_record(db, employee.id, shift.id, today)
        existing.check_out_time = now
        existing.status = calculate_status(existing.check_in_time, existing.check_out_time, existing.date, shift)
        existing.updated_at = now
        record = existing
        action = "check_out"

    await db.commit()
    await db.refresh(record)
    return {
        "id": str(record.id),
        "status": record.status,
        "action": action,
        "check_in_time": record.check_in_time.isoformat() if record.check_in_time else None,
        "check_out_time": record.check_out_time.isoformat() if record.check_out_time else None,
        "distance_meters": round(distance),
        "office": office.name,
    }
```

Note: `calculate_status` is already defined at the top of this file (M2 Task 9) — do not redefine it.

- [ ] **Step 4: Append the route to `backend/app/api/attendance.py`** — add `from app.schemas.attendance import RemoteCheckinRequest` to the existing import line (extend it, don't duplicate the import statement)

```python
@router.post("/remote-checkin")
async def post_remote_checkin(
    payload: RemoteCheckinRequest,
    current: dict = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
):
    result = await attendance_service.remote_checkin(
        db, current["id"], payload.latitude, payload.longitude, payload.accuracy
    )
    return success_response(result)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_attendance.py -v`
Expected: 26 passed (12 existing + 5 from Task 1 + 7 new for Task 2 = actual count may vary slightly; the point is zero failures)

- [ ] **Step 6: Run the full suite to confirm no regressions**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/ --deselect tests/test_e2e_smoke.py -v`
Expected: all passing

- [ ] **Step 7: Commit**

```bash
git add backend/app/services/attendance_service.py backend/app/api/attendance.py backend/tests/test_attendance.py
git commit -m "feat: add POST /api/attendance/remote-checkin (GPS self check-in/out)"
```

---

# Task 3: `finalize_daily_attendance` job

**Files:**
- Create: `backend/app/jobs/finalize_daily_attendance.py`
- Create: `backend/tests/test_finalize_daily_attendance.py`

**Interfaces:**
- Produces: `app.jobs.finalize_daily_attendance.finalize_daily_attendance(session_factory=None, today=None) -> None` — sync function, mirrors `process_device_event.py`'s `session_factory` DI pattern for testability. `today` is also test-only DI (defaults to real VN-local today). **Consumed by Task 4's scheduler registration.**

- [ ] **Step 1: Write the failing tests — create `backend/tests/test_finalize_daily_attendance.py`**

```python
import uuid
from datetime import date

import pytest
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app.db.sync_session import sync_test_engine
from app.jobs.finalize_daily_attendance import finalize_daily_attendance


@pytest.fixture
def sync_session_factory():
    connection = sync_test_engine.connect()
    trans = connection.begin()
    factory = sessionmaker(bind=connection, join_transaction_mode="create_savepoint")
    yield factory
    trans.rollback()
    connection.close()


def _insert_shift(factory, working_days="{1,2,3,4,5}"):
    db = factory()
    shift_id = uuid.uuid4()
    db.execute(
        text(
            "INSERT INTO shifts (id, name, start_time, end_time, tolerance_minutes, working_days) "
            "VALUES (:id, 'T', '08:30', '17:30', 10, :wd)"
        ),
        {"id": shift_id, "wd": working_days},
    )
    db.commit()
    db.close()
    return shift_id


def _insert_employee(factory, shift_id, email):
    db = factory()
    emp_id = uuid.uuid4()
    db.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, allow_remote, is_active) "
            "VALUES (:id, 'T', :email, 'x', 'EMPLOYEE', :shift_id, false, true)"
        ),
        {"id": emp_id, "email": email, "shift_id": shift_id},
    )
    db.commit()
    db.close()
    return emp_id


def test_creates_absent_record_for_employee_with_no_checkin_on_working_day(sync_session_factory):
    shift_id = _insert_shift(sync_session_factory, working_days="{1,2,3,4,5}")
    emp_id = _insert_employee(sync_session_factory, shift_id, "finalize1@test.com")

    finalize_daily_attendance(session_factory=sync_session_factory, today=date(2026, 7, 20))  # Monday

    db = sync_session_factory()
    row = db.execute(text("SELECT status FROM attendance_records WHERE employee_id = :id"), {"id": emp_id}).fetchone()
    assert row.status == "absent"
    db.close()


def test_does_not_create_record_on_a_day_off(sync_session_factory):
    shift_id = _insert_shift(sync_session_factory, working_days="{1,2,3,4,5}")  # Mon-Fri
    emp_id = _insert_employee(sync_session_factory, shift_id, "finalize2@test.com")

    finalize_daily_attendance(session_factory=sync_session_factory, today=date(2026, 7, 25))  # Saturday

    db = sync_session_factory()
    count = db.execute(
        text("SELECT COUNT(*) FROM attendance_records WHERE employee_id = :id"), {"id": emp_id}
    ).scalar()
    assert count == 0
    db.close()


def test_leaves_incomplete_record_unchanged(sync_session_factory):
    shift_id = _insert_shift(sync_session_factory)
    emp_id = _insert_employee(sync_session_factory, shift_id, "finalize3@test.com")
    db = sync_session_factory()
    record_id = uuid.uuid4()
    db.execute(
        text(
            "INSERT INTO attendance_records (id, employee_id, shift_id, date, check_in_time, status, type) "
            "VALUES (:id, :emp, :shift, :date, now(), 'incomplete', 'onsite')"
        ),
        {"id": record_id, "emp": emp_id, "shift": shift_id, "date": date(2026, 7, 20)},
    )
    db.commit()
    db.close()

    finalize_daily_attendance(session_factory=sync_session_factory, today=date(2026, 7, 20))

    db = sync_session_factory()
    row = db.execute(text("SELECT status FROM attendance_records WHERE id = :id"), {"id": record_id}).fetchone()
    assert row.status == "incomplete"
    db.close()


def test_skips_inactive_employees(sync_session_factory):
    shift_id = _insert_shift(sync_session_factory)
    db = sync_session_factory()
    emp_id = uuid.uuid4()
    db.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, allow_remote, is_active) "
            "VALUES (:id, 'T', 'finalize4@test.com', 'x', 'EMPLOYEE', :shift_id, false, false)"
        ),
        {"id": emp_id, "shift_id": shift_id},
    )
    db.commit()
    db.close()

    finalize_daily_attendance(session_factory=sync_session_factory, today=date(2026, 7, 20))

    db = sync_session_factory()
    count = db.execute(
        text("SELECT COUNT(*) FROM attendance_records WHERE employee_id = :id"), {"id": emp_id}
    ).scalar()
    assert count == 0
    db.close()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_finalize_daily_attendance.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.jobs.finalize_daily_attendance'`

- [ ] **Step 3: Create `backend/app/jobs/finalize_daily_attendance.py`**

```python
import uuid
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.db.sync_session import SyncSessionLocal
from app.models.attendance_record import AttendanceRecord
from app.models.employee import Employee
from app.models.shift import Shift

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def finalize_daily_attendance(session_factory=None, today: date | None = None) -> None:
    session_factory = session_factory or SyncSessionLocal
    today = today or datetime.now(VN_TZ).date()
    isoweekday = today.isoweekday()

    with session_factory() as db:
        employees = db.execute(
            select(Employee).where(Employee.is_active == True, Employee.shift_id.is_not(None))  # noqa: E712
        ).scalars().all()
        if not employees:
            return

        shift_ids = {e.shift_id for e in employees}
        shifts = db.execute(select(Shift).where(Shift.id.in_(shift_ids))).scalars().all()
        shift_by_id = {s.id: s for s in shifts}

        existing_emp_ids = set(
            db.execute(
                select(AttendanceRecord.employee_id).where(AttendanceRecord.date == today)
            ).scalars().all()
        )

        now = datetime.now(timezone.utc)
        for emp in employees:
            shift = shift_by_id.get(emp.shift_id)
            if shift is None or isoweekday not in shift.working_days:
                continue
            if emp.id in existing_emp_ids:
                continue  # a record exists — incomplete stays incomplete via calculate_status, nothing to update
            db.add(
                AttendanceRecord(
                    id=uuid.uuid4(), employee_id=emp.id, shift_id=shift.id, date=today,
                    status="absent", type="onsite", created_at=now, updated_at=now,
                )
            )
        db.commit()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_finalize_daily_attendance.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add backend/app/jobs/finalize_daily_attendance.py backend/tests/test_finalize_daily_attendance.py
git commit -m "feat: add finalize_daily_attendance job"
```

---

# Task 4: `rq-scheduler` registration + docker-compose `scheduler` service

**Files:**
- Modify: `backend/requirements.txt` (add `rq-scheduler`)
- Create: `backend/app/jobs/scheduler_registration.py`
- Create: `backend/tests/test_scheduler_registration.py`
- Modify: `docker-compose.yml` (add `scheduler` service)

**Interfaces:**
- Consumes: `finalize_daily_attendance` (Task 3).
- Produces: `app.jobs.scheduler_registration.register(scheduler=None) -> None`, `app.jobs.scheduler_registration.get_scheduler() -> Scheduler`, `app.jobs.scheduler_registration.FINALIZE_CRON_UTC` (the string `"59 16 * * *"`).

**Before writing code:** add `rq-scheduler` to `requirements.txt` and `pip install -r requirements.txt` (or `pip install rq-scheduler` directly into `.venv312`) FIRST, then read the installed package's actual `Scheduler` class (its `__init__.py`/`scheduler.py` in site-packages) to confirm the exact method signatures this step assumes (`cron()`, `get_jobs()`, `cancel()`, and whether a `Job` object from `get_jobs()` exposes `.func_name`). This plan's code below is written from general knowledge of the library, not a verified install — **if any method name or signature differs from what's below, use the real one and note the discrepancy in your report.**

- [ ] **Step 1: Add the dependency — append to `backend/requirements.txt`**

```
rq-scheduler==0.13.1
```

Run: `cd backend && .venv312/Scripts/python.exe -m pip install -r requirements.txt`

- [ ] **Step 2: Verify the installed library's actual API** — read the installed `rq_scheduler` package's source (e.g. `.venv312/Lib/site-packages/rq_scheduler/scheduler.py`) and confirm: does `Scheduler.cron(cron_string, func, repeat=None, timeout=None)` match this signature? Does `Scheduler.get_jobs()` return objects with a `.func_name` attribute? Does `Scheduler.cancel(job)` accept a job object? Note any differences before proceeding — the steps below assume the signatures are as written; adjust if the real library differs.

- [ ] **Step 3: Write the failing tests — create `backend/tests/test_scheduler_registration.py`**

```python
import redis
from rq_scheduler import Scheduler

from app.core.config import settings
from app.jobs.scheduler_registration import register


def _clean_scheduler() -> Scheduler:
    conn = redis.from_url(settings.redis_url)
    scheduler = Scheduler(connection=conn)
    for job in scheduler.get_jobs():
        scheduler.cancel(job)
    return scheduler


def test_register_schedules_exactly_one_finalize_job():
    scheduler = _clean_scheduler()

    register(scheduler)

    jobs = list(scheduler.get_jobs())
    assert len(jobs) == 1
    assert jobs[0].func_name == "app.jobs.finalize_daily_attendance.finalize_daily_attendance"

    scheduler.cancel(jobs[0])


def test_register_is_idempotent_on_repeated_calls():
    scheduler = _clean_scheduler()

    register(scheduler)
    register(scheduler)

    jobs = list(scheduler.get_jobs())
    assert len(jobs) == 1

    scheduler.cancel(jobs[0])
```

This test hits the REAL Redis instance this project's tests already depend on (`REDIS_URL` from `.env`) — matching this codebase's "real infra, no mocks" convention (e.g. `_flush_redis` autouse fixture in `conftest.py` already flushes real Redis between tests, so this won't leak state into other tests).

- [ ] **Step 4: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_scheduler_registration.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.jobs.scheduler_registration'`

- [ ] **Step 5: Create `backend/app/jobs/scheduler_registration.py`**

```python
import redis
from rq_scheduler import Scheduler

from app.core.config import settings
from app.jobs.finalize_daily_attendance import finalize_daily_attendance

# 23:59 Asia/Ho_Chi_Minh = 16:59 UTC. Vietnam has no DST, so this fixed offset never drifts
# (same reasoning as frontend/src/lib/time.js's VN_OFFSET_MS).
FINALIZE_CRON_UTC = "59 16 * * *"

_FINALIZE_FUNC_NAME = "app.jobs.finalize_daily_attendance.finalize_daily_attendance"


def get_scheduler() -> Scheduler:
    return Scheduler(connection=redis.from_url(settings.redis_url))


def register(scheduler: Scheduler | None = None) -> None:
    scheduler = scheduler or get_scheduler()
    # Idempotent: cancel any previously-registered instance of this exact job before
    # re-registering, so restarting the scheduler container doesn't accumulate duplicates.
    for job in scheduler.get_jobs():
        if job.func_name == _FINALIZE_FUNC_NAME:
            scheduler.cancel(job)
    scheduler.cron(FINALIZE_CRON_UTC, func=finalize_daily_attendance, repeat=None, timeout=600)


if __name__ == "__main__":
    register()
    print("finalize_daily_attendance registered: 23:59 Asia/Ho_Chi_Minh (cron 59 16 * * * UTC)")
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_scheduler_registration.py -v`
Expected: 2 passed

- [ ] **Step 7: Add the `scheduler` service to `docker-compose.yml`** — insert as a new top-level service, alongside the existing `worker` service

```yaml
  scheduler:
    build: ./backend
    env_file: .env
    environment:
      DATABASE_URL: ${DATABASE_URL}
      TEST_DATABASE_URL: ${TEST_DATABASE_URL}
      REDIS_URL: ${REDIS_URL}
      SECRET_KEY: ${SECRET_KEY}
    command: sh -c "python -m app.jobs.scheduler_registration && rqscheduler --url ${REDIS_URL}"
    depends_on:
      - postgres
      - redis
```

- [ ] **Step 8: Run the full backend suite to confirm no regressions**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/ --deselect tests/test_e2e_smoke.py -v`
Expected: all passing

- [ ] **Step 9: Commit**

```bash
git add backend/requirements.txt backend/app/jobs/scheduler_registration.py backend/tests/test_scheduler_registration.py docker-compose.yml
git commit -m "feat: register finalize_daily_attendance via rq-scheduler, add scheduler service"
```

---

# Task 5: Frontend — `/remote-checkin` page

**Files:**
- Modify: `frontend/src/api/attendance.js` (append)
- Create: `frontend/src/pages/RemoteCheckin.jsx`
- Create: `frontend/src/pages/RemoteCheckin.test.jsx`
- Modify: `frontend/src/router.jsx` (add route outside `AppShell`)

**Interfaces:**
- Produces: `postRemoteCheckin(payload) -> {id, status, action, check_in_time, check_out_time, distance_meters, office}` in `api/attendance.js`.
- Consumes: `formatTime` from `frontend/src/lib/time.js` (built during the M3-frontend whole-branch-review fix).

- [ ] **Step 1: Write the failing test — create `frontend/src/pages/RemoteCheckin.test.jsx`**

```jsx
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import RemoteCheckin from './RemoteCheckin';

vi.mock('../api/attendance', () => ({
  postRemoteCheckin: vi.fn(),
}));

import { postRemoteCheckin } from '../api/attendance';

describe('RemoteCheckin', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    global.navigator.geolocation = { getCurrentPosition: vi.fn() };
  });

  it('checks in and shows the result on success', async () => {
    global.navigator.geolocation.getCurrentPosition.mockImplementation((success) => {
      success({ coords: { latitude: 16.0678, longitude: 108.2208, accuracy: 10 } });
    });
    postRemoteCheckin.mockResolvedValue({
      id: 'r1', status: 'on_time', action: 'check_in',
      check_in_time: '2026-07-23T01:20:00+00:00', check_out_time: null,
      distance_meters: 12, office: 'Trụ sở chính',
    });

    render(<RemoteCheckin />);
    fireEvent.click(screen.getByRole('button', { name: 'Chấm công' }));

    expect(await screen.findByText(/Đã check-in/)).toBeInTheDocument();
    expect(postRemoteCheckin).toHaveBeenCalledWith({ latitude: 16.0678, longitude: 108.2208, accuracy: 10 });
  });

  it('shows an error message when geolocation permission is denied', async () => {
    global.navigator.geolocation.getCurrentPosition.mockImplementation((_success, error) => {
      error({ code: 1, message: 'User denied Geolocation' });
    });

    render(<RemoteCheckin />);
    fireEvent.click(screen.getByRole('button', { name: 'Chấm công' }));

    expect(await screen.findByText(/Không lấy được vị trí/)).toBeInTheDocument();
  });

  it('shows the backend error message when the API call fails', async () => {
    global.navigator.geolocation.getCurrentPosition.mockImplementation((success) => {
      success({ coords: { latitude: 16.0678, longitude: 108.2208, accuracy: 10 } });
    });
    postRemoteCheckin.mockRejectedValue({
      response: { data: { error: { code: 'LOCATION_TOO_FAR', message: 'Vị trí cách cơ sở 523m, giới hạn 100m' } } },
    });

    render(<RemoteCheckin />);
    fireEvent.click(screen.getByRole('button', { name: 'Chấm công' }));

    expect(await screen.findByText('Vị trí cách cơ sở 523m, giới hạn 100m')).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm run test -- RemoteCheckin`
Expected: FAIL — `Cannot find module './RemoteCheckin'`

- [ ] **Step 3: Append to `frontend/src/api/attendance.js`**

```js
export async function postRemoteCheckin(payload) {
  const { data } = await api.post('/api/attendance/remote-checkin', payload);
  return data.data;
}
```

- [ ] **Step 4: Create `frontend/src/pages/RemoteCheckin.jsx`**

```jsx
import { useState } from 'react';
import Button from '../components/forms/Button';
import { postRemoteCheckin } from '../api/attendance';
import { formatTime } from '../lib/time';

function RemoteCheckin() {
  const [status, setStatus] = useState('idle');
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  function handleCheckin() {
    setStatus('loading');
    setError('');
    if (!navigator.geolocation) {
      setStatus('error');
      setError('Trình duyệt không hỗ trợ định vị GPS');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      async (position) => {
        try {
          const data = await postRemoteCheckin({
            latitude: position.coords.latitude,
            longitude: position.coords.longitude,
            accuracy: position.coords.accuracy,
          });
          setResult(data);
          setStatus('done');
        } catch (err) {
          setStatus('error');
          setError(err.response?.data?.error?.message || 'Không chấm công được, vui lòng thử lại');
        }
      },
      () => {
        setStatus('error');
        setError('Không lấy được vị trí — vui lòng cho phép quyền định vị trong trình duyệt');
      }
    );
  }

  return (
    <div className="min-h-screen bg-surface-app flex items-center justify-center px-5">
      <div className="bg-surface border border-line rounded-2xl shadow-md p-8 w-full max-w-sm text-center">
        <div className="text-2xl font-display font-extrabold text-primary mb-1">FUWA AMS</div>
        <div className="text-sm text-ink-400 mb-6">Chấm công từ xa</div>

        {status !== 'done' && (
          <Button variant="primary" size="lg" onClick={handleCheckin} disabled={status === 'loading'}>
            {status === 'loading' ? 'Đang lấy vị trí...' : 'Chấm công'}
          </Button>
        )}

        {status === 'error' && <div className="text-sm text-danger mt-4">{error}</div>}

        {status === 'done' && result && (
          <div className="text-left mt-2">
            <div className="text-sm text-ink-600 mb-2">
              {result.action === 'check_in' ? 'Đã check-in' : 'Đã check-out'} tại{' '}
              <span className="font-semibold">{result.office}</span>
            </div>
            <div className="text-xs text-ink-400">Giờ vào: {formatTime(result.check_in_time) || '—'}</div>
            <div className="text-xs text-ink-400">Giờ ra: {formatTime(result.check_out_time) || '—'}</div>
            <div className="text-xs text-ink-400">Cách cơ sở: {result.distance_meters}m</div>
          </div>
        )}
      </div>
    </div>
  );
}

export default RemoteCheckin;
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd frontend && npm run test -- RemoteCheckin`
Expected: 3 passed

- [ ] **Step 6: Add the route — modify `frontend/src/router.jsx`** — add the import, and add `{ path: '/remote-checkin', element: <RemoteCheckin /> }` as a **sibling** of the `AppShell` node inside `ProtectedRoute`'s `children` array (not nested inside `AppShell`'s own children — this route must NOT have the admin sidebar)

```jsx
import RemoteCheckin from './pages/RemoteCheckin';
// ...
{
  element: <ProtectedRoute />,
  children: [
    { path: '/remote-checkin', element: <RemoteCheckin /> },
    {
      element: <AppShell />,
      children: [ /* ...existing 6 routes... */ ],
    },
  ],
},
```

- [ ] **Step 7: Run the full frontend suite to confirm no regressions**

Run: `cd frontend && npm run test`
Expected: all passing

- [ ] **Step 8: Commit**

```bash
git add frontend/src/api/attendance.js frontend/src/pages/RemoteCheckin.jsx frontend/src/pages/RemoteCheckin.test.jsx frontend/src/router.jsx
git commit -m "feat: add /remote-checkin page (GPS self check-in/out)"
```

**M4 GPS REMOTE CHECK-IN + FINALIZE JOB SUB-PROJECT COMPLETE** once Task 5 passes. Remaining M4 sub-projects (Reports/Excel, Kiosk, file upload) and the deferred EMPLOYEE self-service frontend are separate specs, to be brainstormed individually.
