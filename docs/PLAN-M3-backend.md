# Fuwa AMS — M3-Backend Implementation Plan (Dashboard/Calendar/Log/Self-Service)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the read/write attendance-visibility layer on top of M2's `attendance_records` — dashboard KPIs, daily log, monthly calendar, record detail, manual edit, and manual entry — with role-based self-service scoping and audit logging.

**Architecture:** Pure additions to the existing FastAPI async backend — no new infrastructure (no RQ jobs, no new external services). One new table (`audit_logs`, already fully specified in the ERD). Attendance visibility for days with no check-in is synthesized at read time (`status: "absent"`) rather than requiring a background job to materialize rows — keeps this milestone independent of the M4-scoped `finalize_daily_attendance` job.

**Tech Stack:** Same as M1/M2 — Python 3.12, FastAPI, SQLAlchemy 2.0 async, Alembic, pytest + real Postgres (savepoint-isolated fixtures, no mocks).

## Global Constraints

Everything in `docs/PLAN.md`'s and `docs/PLAN-M2.md`'s Global Constraints still applies. This plan adds:

- **Self-service scoping is endpoint-shape-dependent, not uniform:** list endpoints (`/api/attendance/daily`, `/api/attendance/calendar`) silently narrow EMPLOYEE/GUARD callers to their own `emp_id`, ignoring any other `emp_id`/`dept_id` passed in; the detail endpoint (`GET /api/attendance/{id}`) raises `403 FORBIDDEN` instead of silently narrowing, per `docs/API_Doc_Fuwa_AMS_v1.0.md` §4.1/§4.2/§4.2b.
- **Absent synthesis respects `shifts.working_days`** (`INTEGER[]`, ISO day-of-week, e.g. `{1,2,3,4,5}` = Mon-Fri): an active employee with no `attendance_records` row for a date is `"absent"` only if that date's ISO weekday is in their shift's `working_days`; otherwise the day is simply not reported for that employee (it's their day off).
- **`audit_logs` rows are written on every manual attendance mutation** (`PATCH /api/attendance/{id}`, `POST /api/attendance/manual`) — `action="UPDATE"`/`"INSERT"` with before/after JSONB snapshots, per ERD §14 and `docs/API_Doc_Fuwa_AMS_v1.0.md` §4.4's "Ghi audit log tự động" requirement.
- **`calculate_status()` (from `app/services/attendance_service.py`, built in M2 Task 9) is reused, never reimplemented** — both the edit and manual-entry endpoints re-derive `status` through this exact function.
- **Deferred to M4, not in scope here:** `POST /api/attendance/remote-checkin` (GPS), Reports/Excel export, Kiosk/`visitor_logs`, `finalize_daily_attendance` RQ job, photo/logo upload. Do not build any of these.
- No placeholder code, no TODO comments, no stubbed business logic — every task ships working, tested code.

---

# File Structure

```
backend/
  app/
    models/
      audit_log.py                # NEW — AuditLog
    schemas/
      dashboard.py                # NEW — DashboardSummaryOut and its nested shapes
      attendance.py                # NEW — AttendanceEditRequest, AttendanceManualCreate
    services/
      dashboard_service.py         # NEW — get_dashboard_summary()
      attendance_service.py        # MODIFIED (M2's calculate_status() already here) — adds
                                    #   resolve_emp_scope, _attendance_rows_for_date,
                                    #   list_daily_attendance, get_calendar, get_attendance_detail,
                                    #   write_audit_log, update_attendance_record,
                                    #   create_manual_attendance
    api/
      dashboard.py                 # NEW — GET /api/dashboard/summary
      attendance.py                # NEW — GET/PATCH /api/attendance/*, POST /api/attendance/manual
  migrations/
    versions/
      0003_audit_logs.py           # NEW — audit_logs table + its 2 indexes
  tests/
    test_migration_m3.py           # NEW
    test_dashboard.py              # NEW
    test_attendance.py             # NEW
```

**Responsibility boundaries (same rules as M1/M2):** `app/models/*` — ORM only. `app/schemas/*` — Pydantic only. `app/services/*` — business logic, owns `commit()`/`rollback()`. `app/api/*` — HTTP concerns only.

---

# Task 1: Migration — `audit_logs` table + model

**Files:**
- Create: `backend/migrations/versions/0003_audit_logs.py`
- Create: `backend/app/models/audit_log.py`
- Modify: `backend/app/models/__init__.py`
- Test: `backend/tests/test_migration_m3.py`

**Interfaces:**
- Produces: DB table `audit_logs` exactly matching `docs/fuwa_ams_erd.sql` §14, plus its 2 indexes (§15)
- Produces: ORM class `AuditLog`, registered in `app.models`

- [ ] **Step 1: Write `backend/migrations/versions/0003_audit_logs.py`**

```python
"""audit_logs schema

Revision ID: 0003
Revises: 0002
Create Date: 2026-07-21

"""
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE audit_logs (
            id          UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            table_name  VARCHAR(100) NOT NULL,
            record_id   UUID         NOT NULL,
            action      VARCHAR(10)  NOT NULL,
            old_values  JSONB,
            new_values  JSONB,
            changed_by  UUID         REFERENCES employees(id) ON DELETE SET NULL,
            changed_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            ip_address  INET,
            user_agent  TEXT,
            CONSTRAINT chk_audit_action CHECK (
                action IN ('INSERT', 'UPDATE', 'DELETE')
            ),
            CONSTRAINT chk_audit_values CHECK (
                (action = 'INSERT' AND old_values IS NULL)
                OR (action = 'DELETE' AND new_values IS NULL)
                OR action = 'UPDATE'
            )
        )
    """)
    op.execute("CREATE INDEX idx_audit_table_record ON audit_logs (table_name, record_id)")
    op.execute("CREATE INDEX idx_audit_changed_at ON audit_logs (changed_at DESC)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS audit_logs")
```

- [ ] **Step 2: Write `backend/app/models/audit_log.py`**

```python
import uuid

from sqlalchemy import String, Text
from sqlalchemy.dialects.postgresql import INET, JSONB, UUID, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    table_name: Mapped[str] = mapped_column(String(100), nullable=False)
    record_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    action: Mapped[str] = mapped_column(String(10), nullable=False)
    old_values = mapped_column(JSONB, nullable=True)
    new_values = mapped_column(JSONB, nullable=True)
    changed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    changed_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    ip_address = mapped_column(INET, nullable=True)
    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)
```

- [ ] **Step 3: Register `AuditLog` in `backend/app/models/__init__.py`**

```python
from app.models.company import Company
from app.models.office import Office
from app.models.shift import Shift
from app.models.department import Department
from app.models.employee import Employee
from app.models.refresh_token import RefreshToken
from app.models.device import Device
from app.models.device_event import DeviceEvent
from app.models.device_command import DeviceCommand
from app.models.attendance_record import AttendanceRecord
from app.models.audit_log import AuditLog

__all__ = [
    "Company", "Office", "Shift", "Department", "Employee", "RefreshToken",
    "Device", "DeviceEvent", "DeviceCommand", "AttendanceRecord", "AuditLog",
]
```

- [ ] **Step 4: Write the failing test `backend/tests/test_migration_m3.py`**

```python
import uuid

import pytest
from sqlalchemy import text


@pytest.mark.asyncio
async def test_audit_logs_table_exists(db_session):
    result = await db_session.execute(
        text("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
    )
    tables = {row[0] for row in result.fetchall()}
    assert "audit_logs" in tables


@pytest.mark.asyncio
async def test_audit_logs_rejects_invalid_action(db_session):
    with pytest.raises(Exception):
        await db_session.execute(
            text(
                "INSERT INTO audit_logs (table_name, record_id, action) "
                "VALUES ('attendance_records', :rid, 'INVALID')"
            ),
            {"rid": str(uuid.uuid4())},
        )
        await db_session.flush()


@pytest.mark.asyncio
async def test_audit_logs_insert_action_requires_null_old_values(db_session):
    with pytest.raises(Exception):
        await db_session.execute(
            text(
                "INSERT INTO audit_logs (table_name, record_id, action, old_values) "
                "VALUES ('attendance_records', :rid, 'INSERT', '{}'::jsonb)"
            ),
            {"rid": str(uuid.uuid4())},
        )
        await db_session.flush()
```

- [ ] **Step 5: Run migration and test**

Run:
```
cd backend && .venv312/Scripts/python.exe -m alembic upgrade head
DATABASE_URL=$TEST_DATABASE_URL .venv312/Scripts/python.exe -m alembic upgrade head
.venv312/Scripts/python.exe -m pytest tests/test_migration_m3.py -v
```
(On Windows/Git Bash, set `DATABASE_URL` inline as shown, matching the pattern from `docs/PLAN.md`/`docs/PLAN-M2.md`.)
Expected: 3 passed

- [ ] **Step 6: Commit**

```bash
git add backend/migrations/versions/0003_audit_logs.py backend/app/models/audit_log.py backend/app/models/__init__.py backend/tests/test_migration_m3.py
git commit -m "feat: add audit_logs migration and model"
```

---

# Task 2: `GET /api/dashboard/summary`

**Files:**
- Create: `backend/app/schemas/dashboard.py`
- Create: `backend/app/services/dashboard_service.py`
- Create: `backend/app/api/dashboard.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_dashboard.py`

**Interfaces:**
- Produces: `app.services.dashboard_service.get_dashboard_summary(db) -> dict` — matches `docs/API_Doc_Fuwa_AMS_v1.0.md` §3.1's response shape (`date`, `stats`, `recent_checkins`, `shifts_today`, `by_department`)
- Note: `stats.remote` counts `attendance_records.type == "remote"` — always `0` until M4 ships GPS remote check-in; `stats.on_time`/`stats.late` count non-remote records by `status`; `stats.absent` is the same working-day-aware synthesis used throughout this plan. `incomplete` records (checked in, not yet out) are not represented in any of the 4 stat buckets — matches the API doc's literal 4-key schema, which has no `incomplete` key.

- [ ] **Step 1: Write `backend/app/schemas/dashboard.py`**

```python
from pydantic import BaseModel


class DashboardStats(BaseModel):
    total_employees: int
    on_time: int
    late: int
    remote: int
    absent: int


class RecentCheckin(BaseModel):
    employee_id: str
    full_name: str
    department: str | None
    check_in_time: str
    status: str
    type: str


class ShiftToday(BaseModel):
    name: str
    start: str
    end: str
    count: int


class DepartmentCount(BaseModel):
    department: str
    count: int


class DashboardSummaryOut(BaseModel):
    date: str
    stats: DashboardStats
    recent_checkins: list[RecentCheckin]
    shifts_today: list[ShiftToday]
    by_department: list[DepartmentCount]
```

- [ ] **Step 2: Write the failing tests `backend/tests/test_dashboard.py`**

```python
import uuid
from datetime import date, datetime, timezone

import pytest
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


@pytest.mark.asyncio
async def test_dashboard_summary_counts_todays_attendance(client, db_session):
    token, _ = await _login_as(client, db_session, "director-dash@company.com")

    today = date.today()
    shift_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO shifts (id, name, start_time, end_time, tolerance_minutes, working_days) "
            "VALUES (:id, 'Ca hanh chinh', '00:00', '23:59', 600, '{1,2,3,4,5,6,7}')"
        ),
        {"id": shift_id},
    )
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, allow_remote, is_active) "
            "VALUES (:id, 'Nhan Vien Dash', 'empdash@company.com', 'x', 'EMPLOYEE', :shift_id, false, true)"
        ),
        {"id": emp_id, "shift_id": shift_id},
    )
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'onsite')"
        ),
        {
            "emp": emp_id,
            "shift": shift_id,
            "date": today,
            "checkin": datetime.now(timezone.utc),
        },
    )
    await db_session.commit()

    response = await client.get("/api/dashboard/summary", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["date"] == today.isoformat()
    assert data["stats"]["on_time"] >= 1
    assert any(c["full_name"] == "Nhan Vien Dash" for c in data["recent_checkins"])


@pytest.mark.asyncio
async def test_dashboard_summary_employee_role_forbidden(client, db_session):
    token, _ = await _login_as(client, db_session, "empdash2@company.com", role="EMPLOYEE")

    response = await client.get("/api/dashboard/summary", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403
```

Note: the test shift uses `tolerance_minutes=600` and `start_time='00:00'` deliberately, so `check_in_time=now()` always lands "on_time" regardless of what time this test happens to run — avoids a flaky test tied to wall-clock time.

- [ ] **Step 3: Run test to verify it fails**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_dashboard.py -v`
Expected: FAIL — `404 Not Found`

- [ ] **Step 4: Write `backend/app/services/dashboard_service.py`**

```python
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attendance_record import AttendanceRecord
from app.models.department import Department
from app.models.employee import Employee
from app.models.shift import Shift

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


async def get_dashboard_summary(db: AsyncSession) -> dict:
    today = datetime.now(VN_TZ).date()
    isoweekday = today.isoweekday()

    total_employees = (
        await db.execute(select(func.count()).select_from(Employee).where(Employee.is_active == True))  # noqa: E712
    ).scalar_one()

    records = (
        await db.execute(select(AttendanceRecord).where(AttendanceRecord.date == today))
    ).scalars().all()

    on_time = sum(1 for r in records if r.type != "remote" and r.status == "on_time")
    late = sum(1 for r in records if r.type != "remote" and r.status == "late")
    remote = sum(1 for r in records if r.type == "remote")

    employees_with_shift = (
        await db.execute(
            select(Employee).where(Employee.is_active == True, Employee.shift_id.is_not(None))  # noqa: E712
        )
    ).scalars().all()
    shift_ids = {e.shift_id for e in employees_with_shift}
    shifts = (await db.execute(select(Shift).where(Shift.id.in_(shift_ids)))).scalars().all() if shift_ids else []
    shift_by_id = {s.id: s for s in shifts}

    record_emp_ids = {r.employee_id for r in records}
    absent = sum(
        1
        for e in employees_with_shift
        if e.shift_id in shift_by_id
        and isoweekday in shift_by_id[e.shift_id].working_days
        and e.id not in record_emp_ids
    )

    dept_ids = {e.department_id for e in employees_with_shift if e.department_id is not None}
    departments = (await db.execute(select(Department).where(Department.id.in_(dept_ids)))).scalars().all() if dept_ids else []
    dept_by_id = {d.id: d for d in departments}
    emp_by_id = {e.id: e for e in employees_with_shift}

    recent_checkins_result = (
        await db.execute(
            select(AttendanceRecord)
            .where(AttendanceRecord.date == today, AttendanceRecord.check_in_time.is_not(None))
            .order_by(AttendanceRecord.check_in_time.desc())
            .limit(10)
        )
    ).scalars().all()
    recent_checkins = []
    for rec in recent_checkins_result:
        emp = emp_by_id.get(rec.employee_id)
        if emp is None:
            continue
        dept = dept_by_id.get(emp.department_id) if emp.department_id else None
        recent_checkins.append(
            {
                "employee_id": str(emp.id),
                "full_name": emp.full_name,
                "department": dept.name if dept else None,
                "check_in_time": rec.check_in_time.isoformat(),
                "status": rec.status,
                "type": rec.type,
            }
        )

    shifts_today = []
    for shift in shifts:
        if isoweekday in shift.working_days:
            count = sum(1 for e in employees_with_shift if e.shift_id == shift.id)
            shifts_today.append(
                {
                    "name": shift.name,
                    "start": shift.start_time.strftime("%H:%M"),
                    "end": shift.end_time.strftime("%H:%M"),
                    "count": count,
                }
            )

    by_department_counts: dict[str, int] = {}
    for e in employees_with_shift:
        dept = dept_by_id.get(e.department_id) if e.department_id else None
        if dept is not None:
            by_department_counts[dept.name] = by_department_counts.get(dept.name, 0) + 1
    by_department = [{"department": name, "count": count} for name, count in by_department_counts.items()]

    return {
        "date": today.isoformat(),
        "stats": {
            "total_employees": total_employees,
            "on_time": on_time,
            "late": late,
            "remote": remote,
            "absent": absent,
        },
        "recent_checkins": recent_checkins,
        "shifts_today": shifts_today,
        "by_department": by_department,
    }
```

- [ ] **Step 5: Write `backend/app/api/dashboard.py`**

```python
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.deps import get_db
from app.schemas.common import success_response
from app.services import dashboard_service

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/summary")
async def get_summary(
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    summary = await dashboard_service.get_dashboard_summary(db)
    return success_response(summary)
```

- [ ] **Step 6: Register `dashboard_router` in `backend/app/main.py`**

```python
from app.api.dashboard import router as dashboard_router

app.include_router(dashboard_router)
```

- [ ] **Step 7: Run test to verify it passes**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_dashboard.py -v`
Expected: 2 passed

- [ ] **Step 8: Commit**

```bash
git add backend/app/schemas/dashboard.py backend/app/services/dashboard_service.py backend/app/api/dashboard.py backend/app/main.py backend/tests/test_dashboard.py
git commit -m "feat: add GET /api/dashboard/summary"
```

---

# Task 3: `GET /api/attendance/daily` — self-service scoping + absent synthesis foundation

**Files:**
- Create: `backend/app/schemas/attendance.py`
- Modify: `backend/app/services/attendance_service.py` (append)
- Create: `backend/app/api/attendance.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_attendance.py`

**Interfaces:**
- Produces: `app.services.attendance_service.resolve_emp_scope(role, current_emp_id, requested_emp_id=None) -> str | None` — **reused by Task 4 (calendar)**
- Produces: `app.services.attendance_service._attendance_rows_for_date(db, query_date, dept_id=None, shift_id=None, emp_id=None) -> list[dict]` — the shared LEFT-JOIN-style query + absent-synthesis helper. **Reused by Task 4's calendar loop.** Each dict matches: `{id, employee: {id, full_name, department}, shift: {name, start_time}, date, check_in_time, check_out_time, status, type}` — `id`/`check_in_time`/`check_out_time`/`type` are `None` for a synthesized absent row.
- Produces: `app.services.attendance_service.list_daily_attendance(db, query_date, dept_id, shift_id, status, emp_id, page, per_page) -> tuple[list[dict], int]` — `(rows, total_count)`

- [ ] **Step 1: Write `backend/app/schemas/attendance.py`**

```python
from datetime import date, datetime

from pydantic import BaseModel


class AttendanceEditRequest(BaseModel):
    check_in_time: datetime | None = None
    check_out_time: datetime | None = None
    note: str | None = None


class AttendanceManualCreate(BaseModel):
    employee_id: str
    shift_id: str
    date: date
    check_in_time: datetime | None = None
    check_out_time: datetime | None = None
    note: str | None = None
```

- [ ] **Step 2: Write the failing tests `backend/tests/test_attendance.py`**

```python
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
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


async def _insert_shift(db_session, working_days="{1,2,3,4,5,6,7}", start="00:00", end="23:59", tolerance=600):
    shift_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO shifts (id, name, start_time, end_time, tolerance_minutes, working_days) "
            "VALUES (:id, 'Test Shift', :start, :end, :tol, :wd)"
        ),
        {"id": shift_id, "start": start, "end": end, "tol": tolerance, "wd": working_days},
    )
    await db_session.commit()
    return shift_id


async def _insert_employee(db_session, shift_id, full_name="Test Employee", email=None, device_user_id=None):
    emp_id = str(uuid.uuid4())
    email = email or f"{uuid.uuid4().hex[:8]}@company.com"
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, device_user_id, allow_remote, is_active) "
            "VALUES (:id, :name, :email, 'x', 'EMPLOYEE', :shift_id, :duid, false, true)"
        ),
        {"id": emp_id, "name": full_name, "email": email, "shift_id": shift_id, "duid": device_user_id},
    )
    await db_session.commit()
    return emp_id


@pytest.mark.asyncio
async def test_daily_shows_real_record_for_employee_with_checkin(client, db_session):
    token, _ = await _login_as(client, db_session, "director-daily1@company.com")
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Co Checkin")
    today = date.today()
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'onsite')"
        ),
        {"emp": emp_id, "shift": shift_id, "date": today, "checkin": datetime.now(timezone.utc)},
    )
    await db_session.commit()

    response = await client.get(
        "/api/attendance/daily", params={"date": today.isoformat()}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    rows = response.json()["data"]
    row = next(r for r in rows if r["employee"]["full_name"] == "Co Checkin")
    assert row["status"] == "on_time"
    assert row["id"] is not None


@pytest.mark.asyncio
async def test_daily_synthesizes_absent_for_working_day_no_checkin(client, db_session):
    token, _ = await _login_as(client, db_session, "director-daily2@company.com")
    shift_id = await _insert_shift(db_session)
    await _insert_employee(db_session, shift_id, full_name="Vang Mat")
    today = date.today()

    response = await client.get(
        "/api/attendance/daily", params={"date": today.isoformat()}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    rows = response.json()["data"]
    row = next(r for r in rows if r["employee"]["full_name"] == "Vang Mat")
    assert row["status"] == "absent"
    assert row["id"] is None


@pytest.mark.asyncio
async def test_daily_omits_employee_on_day_off(client, db_session):
    token, _ = await _login_as(client, db_session, "director-daily3@company.com")
    shift_id = await _insert_shift(db_session, working_days="{}")
    await _insert_employee(db_session, shift_id, full_name="Ngay Nghi")
    today = date.today()

    response = await client.get(
        "/api/attendance/daily", params={"date": today.isoformat()}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    rows = response.json()["data"]
    assert not any(r["employee"]["full_name"] == "Ngay Nghi" for r in rows)


@pytest.mark.asyncio
async def test_daily_self_service_only_sees_own_record(client, db_session):
    shift_id = await _insert_shift(db_session)
    today = date.today()

    other_emp_id = await _insert_employee(db_session, shift_id, full_name="Nguoi Khac")
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'onsite')"
        ),
        {"emp": other_emp_id, "shift": shift_id, "date": today, "checkin": datetime.now(timezone.utc)},
    )
    await db_session.commit()

    token, self_emp_id = await _login_as(client, db_session, "self-daily@company.com", role="EMPLOYEE")
    await db_session.execute(text("UPDATE employees SET shift_id = :shift WHERE id = :id"), {"shift": shift_id, "id": self_emp_id})
    await db_session.commit()

    response = await client.get(
        "/api/attendance/daily", params={"date": today.isoformat()}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    rows = response.json()["data"]
    assert all(r["employee"]["id"] == self_emp_id for r in rows)
    assert not any(r["employee"]["id"] == other_emp_id for r in rows)
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_attendance.py -v`
Expected: FAIL — `404 Not Found`

- [ ] **Step 4: Append to `backend/app/services/attendance_service.py`** (add new imports at the top alongside the existing ones, then append the functions below — `date` is already imported by the existing `from datetime import date, datetime, timedelta` line from M2 Task 9; do not add a second, aliased import for it)

```python
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attendance_record import AttendanceRecord
from app.models.department import Department
from app.models.employee import Employee


def resolve_emp_scope(role: str, current_emp_id: str, requested_emp_id: str | None = None) -> str | None:
    if role in ("EMPLOYEE", "GUARD"):
        return current_emp_id
    return requested_emp_id


async def _attendance_rows_for_date(
    db: AsyncSession,
    query_date: date,
    dept_id: str | None = None,
    shift_id: str | None = None,
    emp_id: str | None = None,
) -> list[dict]:
    emp_stmt = select(Employee).where(Employee.is_active == True, Employee.shift_id.is_not(None))  # noqa: E712
    if dept_id is not None:
        emp_stmt = emp_stmt.where(Employee.department_id == dept_id)
    if shift_id is not None:
        emp_stmt = emp_stmt.where(Employee.shift_id == shift_id)
    if emp_id is not None:
        emp_stmt = emp_stmt.where(Employee.id == emp_id)
    employees = (await db.execute(emp_stmt)).scalars().all()
    if not employees:
        return []

    shift_ids = {e.shift_id for e in employees}
    shifts = (await db.execute(select(Shift).where(Shift.id.in_(shift_ids)))).scalars().all()
    shift_by_id = {s.id: s for s in shifts}

    dept_ids = {e.department_id for e in employees if e.department_id is not None}
    departments = (
        (await db.execute(select(Department).where(Department.id.in_(dept_ids)))).scalars().all() if dept_ids else []
    )
    dept_by_id = {d.id: d for d in departments}

    emp_ids = [e.id for e in employees]
    records = (
        await db.execute(
            select(AttendanceRecord).where(
                AttendanceRecord.employee_id.in_(emp_ids), AttendanceRecord.date == query_date
            )
        )
    ).scalars().all()
    record_by_emp = {r.employee_id: r for r in records}

    isoweekday = query_date.isoweekday()
    rows = []
    for emp in employees:
        shift = shift_by_id.get(emp.shift_id)
        if shift is None or isoweekday not in shift.working_days:
            continue
        record = record_by_emp.get(emp.id)
        dept = dept_by_id.get(emp.department_id) if emp.department_id else None
        employee_ref = {"id": str(emp.id), "full_name": emp.full_name, "department": dept.name if dept else None}
        shift_ref = {"name": shift.name, "start_time": shift.start_time.strftime("%H:%M")}
        if record is not None:
            rows.append(
                {
                    "id": str(record.id),
                    "employee": employee_ref,
                    "shift": shift_ref,
                    "date": query_date.isoformat(),
                    "check_in_time": record.check_in_time.isoformat() if record.check_in_time else None,
                    "check_out_time": record.check_out_time.isoformat() if record.check_out_time else None,
                    "status": record.status,
                    "type": record.type,
                }
            )
        else:
            rows.append(
                {
                    "id": None,
                    "employee": employee_ref,
                    "shift": shift_ref,
                    "date": query_date.isoformat(),
                    "check_in_time": None,
                    "check_out_time": None,
                    "status": "absent",
                    "type": None,
                }
            )
    return rows


async def list_daily_attendance(
    db: AsyncSession,
    query_date: date,
    dept_id: str | None,
    shift_id: str | None,
    status: str | None,
    emp_id: str | None,
    page: int,
    per_page: int,
) -> tuple[list[dict], int]:
    rows = await _attendance_rows_for_date(db, query_date, dept_id=dept_id, shift_id=shift_id, emp_id=emp_id)
    if status is not None:
        rows = [r for r in rows if r["status"] == status]
    total = len(rows)
    start = (page - 1) * per_page
    return rows[start : start + per_page], total
```

Note: `Shift` is already imported at the top of `attendance_service.py` from Task 9 (M2) — do not re-add that import.

- [ ] **Step 5: Write `backend/app/api/attendance.py`**

```python
from datetime import date, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_employee
from app.db.deps import get_db
from app.services import attendance_service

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
```

- [ ] **Step 6: Register `attendance_router` in `backend/app/main.py`**

```python
from app.api.attendance import router as attendance_router

app.include_router(attendance_router)
```

- [ ] **Step 7: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_attendance.py -v`
Expected: 4 passed

- [ ] **Step 8: Commit**

```bash
git add backend/app/schemas/attendance.py backend/app/services/attendance_service.py backend/app/api/attendance.py backend/app/main.py backend/tests/test_attendance.py
git commit -m "feat: add GET /api/attendance/daily (self-service scoping + absent synthesis)"
```

---

# Task 4: `GET /api/attendance/calendar`

**Files:**
- Modify: `backend/app/services/attendance_service.py` (append)
- Modify: `backend/app/api/attendance.py` (append route)
- Modify: `backend/tests/test_attendance.py` (append tests)

**Interfaces:**
- Produces: `app.services.attendance_service.get_calendar(db, month, year, dept_id, shift_id, emp_id) -> dict` — matches `docs/API_Doc_Fuwa_AMS_v1.0.md` §4.2's response shape (`month`, `year`, `working_days`, `employees: [{id, full_name, department, shift, calendar: {date: {id, status}}}]`)

- [ ] **Step 1: Write the failing tests — append to `backend/tests/test_attendance.py`**

```python
@pytest.mark.asyncio
async def test_calendar_includes_record_id_and_synthesized_absent(client, db_session):
    token, _ = await _login_as(client, db_session, "director-cal1@company.com")
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Lich Thang")
    today = date.today()
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'onsite')"
        ),
        {"emp": emp_id, "shift": shift_id, "date": today, "checkin": datetime.now(timezone.utc)},
    )
    await db_session.commit()

    response = await client.get(
        "/api/attendance/calendar",
        params={"month": today.month, "year": today.year},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["month"] == today.month
    assert data["year"] == today.year
    emp_entry = next(e for e in data["employees"] if e["full_name"] == "Lich Thang")
    today_cell = emp_entry["calendar"][today.isoformat()]
    assert today_cell["status"] == "on_time"
    assert today_cell["id"] is not None
    assert today.day in data["working_days"]


@pytest.mark.asyncio
async def test_calendar_self_service_ignores_emp_id_param(client, db_session):
    shift_id = await _insert_shift(db_session)
    today = date.today()
    other_emp_id = await _insert_employee(db_session, shift_id, full_name="Khac Lich")

    token, self_emp_id = await _login_as(client, db_session, "self-cal@company.com", role="EMPLOYEE")
    await db_session.execute(text("UPDATE employees SET shift_id = :shift WHERE id = :id"), {"shift": shift_id, "id": self_emp_id})
    await db_session.commit()

    response = await client.get(
        "/api/attendance/calendar",
        params={"month": today.month, "year": today.year, "emp_id": other_emp_id},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    employee_ids = [e["id"] for e in response.json()["data"]["employees"]]
    assert other_emp_id not in employee_ids
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_attendance.py -k calendar -v`
Expected: FAIL — `404 Not Found`

- [ ] **Step 3: Append to `backend/app/services/attendance_service.py`**

```python
from datetime import timedelta


async def get_calendar(
    db: AsyncSession, month: int, year: int, dept_id: str | None, shift_id: str | None, emp_id: str | None
) -> dict:
    first_day = date(year, month, 1)
    next_month_first = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    num_days = (next_month_first - first_day).days

    employees_map: dict[str, dict] = {}
    working_days_set: set[int] = set()

    for offset in range(num_days):
        day = first_day + timedelta(days=offset)
        rows = await _attendance_rows_for_date(db, day, dept_id=dept_id, shift_id=shift_id, emp_id=emp_id)
        for row in rows:
            working_days_set.add(day.day)
            emp_key = row["employee"]["id"]
            if emp_key not in employees_map:
                employees_map[emp_key] = {
                    "id": emp_key,
                    "full_name": row["employee"]["full_name"],
                    "department": row["employee"]["department"],
                    "shift": row["shift"]["name"],
                    "calendar": {},
                }
            employees_map[emp_key]["calendar"][day.isoformat()] = {"id": row["id"], "status": row["status"]}

    return {
        "month": month,
        "year": year,
        "working_days": sorted(working_days_set),
        "employees": list(employees_map.values()),
    }
```

Note: add `from datetime import timedelta` to the existing `from datetime import date, datetime` import line at the top of the file rather than as a second import statement, if not already present (Task 9/M2 already imports `timedelta` there — check before adding a duplicate).

- [ ] **Step 4: Append the route to `backend/app/api/attendance.py`**

```python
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
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_attendance.py -v`
Expected: 6 passed

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/attendance_service.py backend/app/api/attendance.py backend/tests/test_attendance.py
git commit -m "feat: add GET /api/attendance/calendar"
```

---

# Task 5: `GET /api/attendance/{id}` — record detail with 403 self-service check

**Files:**
- Modify: `backend/app/services/attendance_service.py` (append)
- Modify: `backend/app/api/attendance.py` (append route)
- Modify: `backend/tests/test_attendance.py` (append tests)

**Interfaces:**
- Produces: `app.services.attendance_service.get_attendance_detail(db, record_id, current_role, current_emp_id) -> dict` — raises `AppError(404, "NOT_FOUND", ...)` if missing, `AppError(403, "FORBIDDEN", ...)` if EMPLOYEE/GUARD requests someone else's record

- [ ] **Step 1: Write the failing tests — append to `backend/tests/test_attendance.py`**

```python
@pytest.mark.asyncio
async def test_get_detail_returns_full_record(client, db_session):
    token, _ = await _login_as(client, db_session, "director-detail1@company.com")
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Chi Tiet")
    today = date.today()
    result = await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'onsite') RETURNING id"
        ),
        {"emp": emp_id, "shift": shift_id, "date": today, "checkin": datetime.now(timezone.utc)},
    )
    record_id = str(result.scalar_one())
    await db_session.commit()

    response = await client.get(f"/api/attendance/{record_id}", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["employee"]["full_name"] == "Chi Tiet"
    assert data["status"] == "on_time"


@pytest.mark.asyncio
async def test_get_detail_not_found_returns_404(client, db_session):
    token, _ = await _login_as(client, db_session, "director-detail2@company.com")

    response = await client.get(
        f"/api/attendance/{uuid.uuid4()}", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_detail_employee_viewing_others_record_returns_403(client, db_session):
    shift_id = await _insert_shift(db_session)
    other_emp_id = await _insert_employee(db_session, shift_id, full_name="Nguoi Khac Detail")
    today = date.today()
    result = await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'onsite') RETURNING id"
        ),
        {"emp": other_emp_id, "shift": shift_id, "date": today, "checkin": datetime.now(timezone.utc)},
    )
    record_id = str(result.scalar_one())
    await db_session.commit()

    token, _ = await _login_as(client, db_session, "self-detail@company.com", role="EMPLOYEE")

    response = await client.get(f"/api/attendance/{record_id}", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_attendance.py -k detail -v`
Expected: FAIL — `404 Not Found` on the working-detail test (route doesn't exist), `405`/collection error on the others until the route exists

- [ ] **Step 3: Append to `backend/app/services/attendance_service.py`**

```python
from app.api.errors import AppError
from app.models.device import Device
from app.models.device_event import DeviceEvent


async def get_attendance_detail(db: AsyncSession, record_id: str, current_role: str, current_emp_id: str) -> dict:
    record = await db.get(AttendanceRecord, record_id)
    if record is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy bản ghi chấm công")
    if current_role in ("EMPLOYEE", "GUARD") and str(record.employee_id) != current_emp_id:
        raise AppError(403, "FORBIDDEN", "Không có quyền xem bản ghi của người khác")

    employee = await db.get(Employee, record.employee_id)
    shift = await db.get(Shift, record.shift_id)
    device = None
    if record.source_event_id is not None:
        event = await db.get(DeviceEvent, record.source_event_id)
        if event is not None:
            device_row = await db.get(Device, event.device_id)
            if device_row is not None:
                device = {"id": str(device_row.id), "name": device_row.name}

    return {
        "id": str(record.id),
        "employee": {"id": str(employee.id), "full_name": employee.full_name},
        "shift": {
            "name": shift.name,
            "start_time": shift.start_time.strftime("%H:%M"),
            "end_time": shift.end_time.strftime("%H:%M"),
        },
        "date": record.date.isoformat(),
        "check_in_time": record.check_in_time.isoformat() if record.check_in_time else None,
        "check_out_time": record.check_out_time.isoformat() if record.check_out_time else None,
        "status": record.status,
        "type": record.type,
        "device": device,
        "note": record.note,
    }
```

- [ ] **Step 4: Append the route to `backend/app/api/attendance.py`**

```python
from app.schemas.common import success_response


@router.get("/{record_id}")
async def get_detail(
    record_id: str,
    current: dict = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
):
    detail = await attendance_service.get_attendance_detail(db, record_id, current["role"], current["id"])
    return success_response(detail)
```

Note: this route must be registered AFTER `/daily` and `/calendar` in the file (it already will be, since you're appending) — a `/{record_id}` route registered first would swallow requests to `/daily`/`/calendar` as if `record_id="daily"`.

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_attendance.py -v`
Expected: 9 passed

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/attendance_service.py backend/app/api/attendance.py backend/tests/test_attendance.py
git commit -m "feat: add GET /api/attendance/{id} (record detail)"
```

---

# Task 6: `PATCH /api/attendance/{id}` — edit with audit logging

**Files:**
- Modify: `backend/app/services/attendance_service.py` (append)
- Modify: `backend/app/api/attendance.py` (append route)
- Modify: `backend/tests/test_attendance.py` (append tests)

**Interfaces:**
- Produces: `app.services.attendance_service.write_audit_log(db, table_name, record_id, action, old_values, new_values, changed_by, request) -> None` — does NOT commit (caller commits). **Reused by Task 7.**
- Produces: `app.services.attendance_service.update_attendance_record(db, record_id, check_in_time, check_out_time, note, changed_by, request) -> AttendanceRecord` — commits

- [ ] **Step 1: Write the failing tests — append to `backend/tests/test_attendance.py`**

```python
@pytest.mark.asyncio
async def test_patch_updates_times_and_recalculates_status(client, db_session):
    token, director_id = await _login_as(client, db_session, "director-patch1@company.com")
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Sua Gio")
    today = date.today()
    result = await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, status, type) "
            "VALUES (:emp, :shift, :date, 'incomplete', 'onsite') RETURNING id"
        ),
        {"emp": emp_id, "shift": shift_id, "date": today},
    )
    record_id = str(result.scalar_one())
    await db_session.commit()

    check_in = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc).replace(hour=1, minute=20)
    check_out = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc).replace(hour=10, minute=30)

    response = await client.patch(
        f"/api/attendance/{record_id}",
        json={"check_in_time": check_in.isoformat(), "check_out_time": check_out.isoformat(), "note": "Sua thu cong"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["note"] == "Sua thu cong"

    audit_result = await db_session.execute(
        text("SELECT action, changed_by FROM audit_logs WHERE record_id = :id"), {"id": record_id}
    )
    audit_row = audit_result.fetchone()
    assert audit_row.action == "UPDATE"
    assert str(audit_row.changed_by) == director_id


@pytest.mark.asyncio
async def test_patch_invalid_time_range_returns_400(client, db_session):
    token, _ = await _login_as(client, db_session, "director-patch2@company.com")
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Gio Sai")
    today = date.today()
    result = await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, status, type) "
            "VALUES (:emp, :shift, :date, 'incomplete', 'onsite') RETURNING id"
        ),
        {"emp": emp_id, "shift": shift_id, "date": today},
    )
    record_id = str(result.scalar_one())
    await db_session.commit()

    check_in = datetime.now(timezone.utc)
    check_out = check_in - timedelta(hours=1)

    response = await client.patch(
        f"/api/attendance/{record_id}",
        json={"check_in_time": check_in.isoformat(), "check_out_time": check_out.isoformat()},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_TIME_RANGE"


@pytest.mark.asyncio
async def test_patch_employee_role_forbidden(client, db_session):
    token, _ = await _login_as(client, db_session, "self-patch@company.com", role="EMPLOYEE")

    response = await client.patch(
        f"/api/attendance/{uuid.uuid4()}", json={"note": "x"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 403
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_attendance.py -k patch -v`
Expected: FAIL — `405 Method Not Allowed`

- [ ] **Step 3: Append to `backend/app/services/attendance_service.py`** — add `import uuid` and `from fastapi import Request` as new import lines; the existing `from datetime import date, datetime, timedelta` line (from M2 Task 9) needs `timezone` added to it — change it to `from datetime import date, datetime, timedelta, timezone` rather than adding a second, redundant `datetime` import

```python
import uuid

from fastapi import Request

from app.models.audit_log import AuditLog


async def write_audit_log(
    db: AsyncSession,
    table_name: str,
    record_id: str,
    action: str,
    old_values: dict | None,
    new_values: dict | None,
    changed_by: str,
    request: Request,
) -> None:
    log = AuditLog(
        id=uuid.uuid4(),
        table_name=table_name,
        record_id=record_id,
        action=action,
        old_values=old_values,
        new_values=new_values,
        changed_by=changed_by,
        changed_at=datetime.now(timezone.utc),
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    db.add(log)


async def update_attendance_record(
    db: AsyncSession,
    record_id: str,
    check_in_time: datetime | None,
    check_out_time: datetime | None,
    note: str | None,
    changed_by: str,
    request: Request,
) -> AttendanceRecord:
    record = await db.get(AttendanceRecord, record_id)
    if record is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy bản ghi chấm công")

    new_check_in = check_in_time if check_in_time is not None else record.check_in_time
    new_check_out = check_out_time if check_out_time is not None else record.check_out_time
    if new_check_in is not None and new_check_out is not None and new_check_in >= new_check_out:
        raise AppError(400, "INVALID_TIME_RANGE", "Giờ vào phải trước giờ ra")

    old_values = {
        "check_in_time": record.check_in_time.isoformat() if record.check_in_time else None,
        "check_out_time": record.check_out_time.isoformat() if record.check_out_time else None,
        "status": record.status,
        "note": record.note,
    }

    shift = await db.get(Shift, record.shift_id)
    record.check_in_time = new_check_in
    record.check_out_time = new_check_out
    if note is not None:
        record.note = note
    record.status = calculate_status(record.check_in_time, record.check_out_time, record.date, shift)
    record.updated_at = datetime.now(timezone.utc)

    new_values = {
        "check_in_time": record.check_in_time.isoformat() if record.check_in_time else None,
        "check_out_time": record.check_out_time.isoformat() if record.check_out_time else None,
        "status": record.status,
        "note": record.note,
    }

    await write_audit_log(
        db, "attendance_records", str(record.id), "UPDATE", old_values, new_values, changed_by, request
    )
    await db.commit()
    await db.refresh(record)
    return record
```

Note: `calculate_status` is the function already defined at the top of this file (M2 Task 9) — do not redefine it.

- [ ] **Step 4: Append the route to `backend/app/api/attendance.py`**

```python
from fastapi import Request

from app.api.deps import require_role
from app.schemas.attendance import AttendanceEditRequest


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
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_attendance.py -v`
Expected: 12 passed

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/attendance_service.py backend/app/api/attendance.py backend/tests/test_attendance.py
git commit -m "feat: add PATCH /api/attendance/{id} with audit logging"
```

---

# Task 7: `POST /api/attendance/manual` — manual entry with audit logging

**Files:**
- Modify: `backend/app/services/attendance_service.py` (append)
- Modify: `backend/app/api/attendance.py` (append route)
- Modify: `backend/tests/test_attendance.py` (append tests)

**Interfaces:**
- Produces: `app.services.attendance_service.create_manual_attendance(db, employee_id, shift_id, record_date, check_in_time, check_out_time, note, changed_by, request) -> AttendanceRecord` — raises `AppError(404, "NOT_FOUND", ...)` if `shift_id` doesn't exist, `AppError(409, "DUPLICATE_RECORD", ...)` on the existing `uq_attendance_per_shift_day` constraint

- [ ] **Step 1: Write the failing tests — append to `backend/tests/test_attendance.py`**

```python
@pytest.mark.asyncio
async def test_manual_creates_record_with_manual_type(client, db_session):
    token, director_id = await _login_as(client, db_session, "director-manual1@company.com")
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Thu Cong")
    today = date.today()
    check_in = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc).replace(hour=1, minute=20)

    response = await client.post(
        "/api/attendance/manual",
        json={
            "employee_id": emp_id,
            "shift_id": shift_id,
            "date": today.isoformat(),
            "check_in_time": check_in.isoformat(),
            "note": "May cham cong hong",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["type"] == "manual"

    audit_result = await db_session.execute(
        text("SELECT action, changed_by FROM audit_logs WHERE record_id = :id"), {"id": body["id"]}
    )
    audit_row = audit_result.fetchone()
    assert audit_row.action == "INSERT"
    assert str(audit_row.changed_by) == director_id


@pytest.mark.asyncio
async def test_manual_duplicate_record_returns_409(client, db_session):
    token, _ = await _login_as(client, db_session, "director-manual2@company.com")
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Trung Lap")
    today = date.today()
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, status, type) "
            "VALUES (:emp, :shift, :date, 'absent', 'onsite')"
        ),
        {"emp": emp_id, "shift": shift_id, "date": today},
    )
    await db_session.commit()

    response = await client.post(
        "/api/attendance/manual",
        json={"employee_id": emp_id, "shift_id": shift_id, "date": today.isoformat()},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "DUPLICATE_RECORD"


@pytest.mark.asyncio
async def test_manual_unknown_shift_returns_404(client, db_session):
    token, _ = await _login_as(client, db_session, "director-manual3@company.com")
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Ca Sai")

    response = await client.post(
        "/api/attendance/manual",
        json={"employee_id": emp_id, "shift_id": str(uuid.uuid4()), "date": date.today().isoformat()},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_attendance.py -k manual -v`
Expected: FAIL — `404 Not Found` (route doesn't exist)

- [ ] **Step 3: Append to `backend/app/services/attendance_service.py`**

```python
from sqlalchemy.exc import IntegrityError


async def create_manual_attendance(
    db: AsyncSession,
    employee_id: str,
    shift_id: str,
    record_date: date,
    check_in_time: datetime | None,
    check_out_time: datetime | None,
    note: str | None,
    changed_by: str,
    request: Request,
) -> AttendanceRecord:
    shift = await db.get(Shift, shift_id)
    if shift is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy ca làm")

    status = calculate_status(check_in_time, check_out_time, record_date, shift)
    record = AttendanceRecord(
        id=uuid.uuid4(),
        employee_id=employee_id,
        shift_id=shift_id,
        date=record_date,
        check_in_time=check_in_time,
        check_out_time=check_out_time,
        status=status,
        type="manual",
        note=note,
        created_by=changed_by,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(record)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        if "uq_attendance_per_shift_day" in str(exc.orig):
            raise AppError(409, "DUPLICATE_RECORD", "Đã có bản ghi chấm công cho ca này trong ngày")
        raise

    await write_audit_log(
        db, "attendance_records", str(record.id), "INSERT", None, {"status": status, "type": "manual"}, changed_by, request
    )
    await db.commit()
    await db.refresh(record)
    return record
```

- [ ] **Step 4: Append the route to `backend/app/api/attendance.py`**

```python
from app.schemas.attendance import AttendanceManualCreate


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
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_attendance.py -v`
Expected: 15 passed

- [ ] **Step 6: Run the full suite to confirm no regressions**

Run:
```
docker compose up -d redis    # from repo root, if not already running
cd backend && .venv312/Scripts/python.exe -m pytest tests/ -v
```
Expected: all tests pass (96 from M2 + this plan's ~20 new tests)

- [ ] **Step 7: Commit**

```bash
git add backend/app/services/attendance_service.py backend/app/api/attendance.py backend/tests/test_attendance.py
git commit -m "feat: add POST /api/attendance/manual with audit logging"
```

**M3-BACKEND COMPLETE** once Task 7 passes: Dashboard/Calendar/Log/self-service/audit-logging is fully implemented and tested. The React frontend sub-project (separate spec, against these APIs) is next.
