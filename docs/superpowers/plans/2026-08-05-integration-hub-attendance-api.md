# Integration Hub Attendance API — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a REST API on Fuwa AMS (OAuth2 client-credentials auth + DB-trigger-driven change feed) so the Fuwa Integration Hub's `hr_erp_adapter` can sync attendance/employee/department/office/shift data.

**Architecture:** New, self-contained `app/api/integration.py` module — 1 token-issuing endpoint (OAuth2 client-credentials) and 1 cursor-paginated events endpoint reading from a `integration_events` outbox table. The outbox is populated by a Postgres trigger on 5 existing business tables, so every existing write path (webhook, remote check-in, kiosk, manual edit, finalize job) gets change-feed coverage automatically with zero changes to existing service code.

**Tech Stack:** Same as rest of `backend/` — FastAPI (async), SQLAlchemy 2.0 async, Alembic raw-SQL migrations, PostgreSQL, python-jose (JWT), passlib+bcrypt, RQ + RQ Scheduler for the retention job.

**Source spec:** `docs/superpowers/specs/2026-08-05-integration-hub-attendance-api-design.md` — read it first for the "why" behind each decision below.

## Global Constraints

- Python 3.11+, FastAPI async, SQLAlchemy 2.0 async style in the request path — RQ jobs are the sole established exception, using `SyncSessionLocal`/`sync_test_engine` (see `app/jobs/finalize_daily_attendance.py`) because RQ workers run outside an event loop.
- All API responses use the envelope `{"success": true, "data": ...}` / `{"success": false, "error": {"code", "message"}}` — via `app.schemas.common.success_response`/`error_response` and the existing `AppError` exception handler in `app/main.py`.
- Soft-delete/revoke only — no hard DELETE on business or auth tables. `integration_clients.is_active=false` revokes a client; rows are never deleted (mirrors `refresh_tokens`/`employees` pattern).
- Migrations execute raw SQL via `op.execute()`, sequential numeric filenames (`0001`...`0009` exist; this plan adds `0010`), matching every existing migration in `backend/migrations/versions/`.
- TDD: write the failing test first, watch it fail for the expected reason, then implement.
- No placeholder code — every step below is complete, runnable code.
- New JWTs must not silently interoperate with the existing user-login JWT path — see Task 3's fix to `get_current_employee` for why this matters here specifically.

---

# File Structure

```
backend/
  migrations/versions/
    0010_integration_events.py        # NEW — tables, trigger, backfill (Task 1)
  app/
    models/
      integration_event.py            # NEW (Task 2)
      integration_client.py           # NEW (Task 2)
      __init__.py                     # MODIFY — register 2 new models (Task 2)
    core/
      security.py                     # MODIFY — create_integration_token/decode_integration_token (Task 2)
      config.py                       # MODIFY — integration_token_expire_seconds (Task 2)
    schemas/
      integration.py                  # NEW — IntegrationTokenRequest (Task 2)
    services/
      integration_service.py          # NEW — issue_token (Task 2), list_events (Task 3)
    api/
      integration.py                  # NEW — POST /oauth/token (Task 2), GET /events (Task 3)
      deps.py                         # MODIFY — get_current_integration_client (Task 3), defensive fix to get_current_employee (Task 3)
      errors.py                       # (unchanged, reused)
    main.py                           # MODIFY — register integration_router (Task 2)
    jobs/
      purge_integration_events.py     # NEW (Task 4)
      scheduler_registration.py       # MODIFY — register purge cron (Task 4)
    scripts/
      create_integration_client.py    # NEW (Task 5)
  tests/
    test_integration_migration.py     # NEW (Task 1)
    test_integration_auth.py          # NEW (Task 2)
    test_integration_events.py        # NEW (Task 3)
    test_integration_purge_job.py     # NEW (Task 4)
    test_create_integration_client.py # NEW (Task 5)
  docs/decisions.md                   # MODIFY — log the get_current_employee gap found in Task 3
```

---

# Task 1: Migration — `integration_events` + `integration_clients` + trigger + backfill

**Files:**
- Create: `backend/migrations/versions/0010_integration_events.py`
- Test: `backend/tests/test_integration_migration.py`

**Interfaces:**
- Produces: tables `integration_events`, `integration_clients`; function `fn_emit_integration_event()`; triggers `trg_emit_integration_event_<table>` on `employees`, `departments`, `offices`, `shifts`, `attendance_records` — firing `AFTER INSERT OR UPDATE`, writing one row per change into `integration_events` (`entity_type`, `entity_id`, `action`, `payload` = `to_jsonb(NEW)`, `occurred_at`).

- [ ] **Step 1: Write the failing test `backend/tests/test_integration_migration.py`**

```python
import uuid
from datetime import date

import pytest
from sqlalchemy import text


async def _insert_department(db_session, name="Test Dept"):
    dept_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO departments (id, name) VALUES (:id, :name)"),
        {"id": dept_id, "name": name},
    )
    await db_session.commit()
    return dept_id


async def _insert_office(db_session, name="Test Office"):
    office_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO offices (id, name) VALUES (:id, :name)"),
        {"id": office_id, "name": name},
    )
    await db_session.commit()
    return office_id


async def _insert_shift(db_session, name="Test Shift"):
    shift_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO shifts (id, name, start_time, end_time) VALUES (:id, :name, '08:00', '17:00')"),
        {"id": shift_id, "name": name},
    )
    await db_session.commit()
    return shift_id


async def _insert_employee(db_session, shift_id=None, email=None):
    emp_id = str(uuid.uuid4())
    email = email or f"{uuid.uuid4().hex[:8]}@company.com"
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, allow_remote, is_active) "
            "VALUES (:id, 'Test Employee', :email, 'x', 'EMPLOYEE', :shift_id, false, true)"
        ),
        {"id": emp_id, "email": email, "shift_id": shift_id},
    )
    await db_session.commit()
    return emp_id


async def _insert_attendance_record(db_session, emp_id, shift_id, record_date):
    record_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (id, employee_id, shift_id, date, status, type) "
            "VALUES (:id, :emp, :shift, :date, 'on_time', 'onsite')"
        ),
        {"id": record_id, "emp": emp_id, "shift": shift_id, "date": record_date},
    )
    await db_session.commit()
    return record_id


async def _latest_event(db_session, entity_type, entity_id):
    result = await db_session.execute(
        text(
            "SELECT id, action, payload FROM integration_events "
            "WHERE entity_type = :et AND entity_id = :eid ORDER BY id DESC LIMIT 1"
        ),
        {"et": entity_type, "eid": entity_id},
    )
    return result.mappings().first()


@pytest.mark.asyncio
async def test_tables_exist(db_session):
    result = await db_session.execute(
        text("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
    )
    tables = {row[0] for row in result.fetchall()}
    assert "integration_events" in tables
    assert "integration_clients" in tables


@pytest.mark.asyncio
async def test_insert_department_emits_event(db_session):
    dept_id = await _insert_department(db_session, name="Trigger Test Dept")
    event = await _latest_event(db_session, "department", dept_id)
    assert event is not None
    assert event["action"] == "insert"
    assert event["payload"]["name"] == "Trigger Test Dept"


@pytest.mark.asyncio
async def test_insert_office_emits_event(db_session):
    office_id = await _insert_office(db_session, name="Trigger Test Office")
    event = await _latest_event(db_session, "office", office_id)
    assert event is not None
    assert event["action"] == "insert"
    assert event["payload"]["name"] == "Trigger Test Office"


@pytest.mark.asyncio
async def test_insert_shift_emits_event(db_session):
    shift_id = await _insert_shift(db_session, name="Trigger Test Shift")
    event = await _latest_event(db_session, "shift", shift_id)
    assert event is not None
    assert event["action"] == "insert"
    assert event["payload"]["name"] == "Trigger Test Shift"


@pytest.mark.asyncio
async def test_insert_employee_emits_event(db_session):
    emp_id = await _insert_employee(db_session)
    event = await _latest_event(db_session, "employee", emp_id)
    assert event is not None
    assert event["action"] == "insert"
    assert event["payload"]["full_name"] == "Test Employee"


@pytest.mark.asyncio
async def test_insert_attendance_record_emits_event(db_session):
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id=shift_id)
    record_id = await _insert_attendance_record(db_session, emp_id, shift_id, date(2026, 8, 5))
    event = await _latest_event(db_session, "attendance_record", record_id)
    assert event is not None
    assert event["action"] == "insert"
    assert event["payload"]["status"] == "on_time"


@pytest.mark.asyncio
async def test_update_employee_emits_update_event_with_new_payload(db_session):
    emp_id = await _insert_employee(db_session)
    await db_session.execute(
        text("UPDATE employees SET full_name = 'Renamed Employee' WHERE id = :id"),
        {"id": emp_id},
    )
    await db_session.commit()
    event = await _latest_event(db_session, "employee", emp_id)
    assert event["action"] == "update"
    assert event["payload"]["full_name"] == "Renamed Employee"


@pytest.mark.asyncio
async def test_every_department_row_has_at_least_one_insert_event(db_session):
    # Proves the backfill guarantee generically: this holds for freshly-inserted rows
    # (covered by the trigger) AND for rows that existed before this migration ran
    # (covered by the backfill INSERT...SELECT) -- one invariant, both mechanisms.
    await _insert_department(db_session, name="Coverage Check Dept")
    missing = await db_session.execute(
        text(
            "SELECT d.id FROM departments d "
            "WHERE NOT EXISTS ("
            "  SELECT 1 FROM integration_events e "
            "  WHERE e.entity_type = 'department' AND e.entity_id = d.id AND e.action = 'insert'"
            ")"
        )
    )
    assert missing.fetchall() == []
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `cd backend && pytest tests/test_integration_migration.py -v`
Expected: FAIL — `relation "integration_events" does not exist` (or similar `UndefinedTable` error)

- [ ] **Step 3: Write `backend/migrations/versions/0010_integration_events.py`**

```python
"""integration_events + integration_clients -- change-feed outbox for Fuwa Integration Hub

Revision ID: 0010
Revises: 0009
Create Date: 2026-08-05

"""
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

_TRIGGER_TABLES = (
    ("employees", "employee"),
    ("departments", "department"),
    ("offices", "office"),
    ("shifts", "shift"),
    ("attendance_records", "attendance_record"),
)


def upgrade() -> None:
    op.execute("""
        CREATE TABLE integration_events (
            id           BIGSERIAL    PRIMARY KEY,
            entity_type  VARCHAR(30)  NOT NULL,
            entity_id    UUID         NOT NULL,
            action       VARCHAR(10)  NOT NULL,
            payload      JSONB        NOT NULL,
            occurred_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            CONSTRAINT chk_integration_events_entity_type CHECK (
                entity_type IN ('attendance_record','employee','department','office','shift')
            ),
            CONSTRAINT chk_integration_events_action CHECK (action IN ('insert','update'))
        )
    """)
    op.execute("CREATE INDEX idx_integration_events_occurred_at ON integration_events (occurred_at)")

    op.execute("""
        CREATE TABLE integration_clients (
            id                  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            client_id           VARCHAR(100) NOT NULL,
            client_secret_hash  VARCHAR(255) NOT NULL,
            name                VARCHAR(255) NOT NULL,
            scopes              TEXT[]       NOT NULL DEFAULT '{hr:read}',
            is_active           BOOLEAN      NOT NULL DEFAULT true,
            last_used_at        TIMESTAMPTZ,
            created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_integration_clients_client_id UNIQUE (client_id)
        )
    """)

    # Generic outbox trigger: TG_ARGV[0] carries the canonical entity_type for whichever
    # table this instance is attached to (see the per-table CREATE TRIGGER calls below).
    # Deliberately minimal (to_jsonb + INSERT only, no branching) -- this runs inside the
    # SAME transaction as the business write, so a bug here would roll back real attendance
    # data too. See docs/superpowers/specs/2026-08-05-integration-hub-attendance-api-design.md
    # section 2.3 for the full tradeoff reasoning.
    op.execute("""
        CREATE OR REPLACE FUNCTION fn_emit_integration_event()
        RETURNS TRIGGER AS $$
        BEGIN
            INSERT INTO integration_events (entity_type, entity_id, action, payload)
            VALUES (TG_ARGV[0], NEW.id, lower(TG_OP), to_jsonb(NEW));
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
    """)

    for table_name, entity_type in _TRIGGER_TABLES:
        op.execute(f"""
            CREATE TRIGGER trg_emit_integration_event_{table_name}
                AFTER INSERT OR UPDATE ON {table_name}
                FOR EACH ROW EXECUTE FUNCTION fn_emit_integration_event('{entity_type}')
        """)

    # Backfill: seed an 'insert' event for every row that already existed when this
    # migration ran, so the Hub's very first sync (after_id=0) sees full history through
    # the same single mechanism instead of needing a separate bootstrap endpoint.
    for table_name, entity_type in _TRIGGER_TABLES:
        op.execute(f"""
            INSERT INTO integration_events (entity_type, entity_id, action, payload)
            SELECT '{entity_type}', id, 'insert', to_jsonb({table_name}) FROM {table_name}
        """)


def downgrade() -> None:
    for table_name, _entity_type in _TRIGGER_TABLES:
        op.execute(f"DROP TRIGGER IF EXISTS trg_emit_integration_event_{table_name} ON {table_name}")
    op.execute("DROP FUNCTION IF EXISTS fn_emit_integration_event")
    op.execute("DROP TABLE IF EXISTS integration_clients")
    op.execute("DROP TABLE IF EXISTS integration_events")
```

- [ ] **Step 4: Run migrations on the dev and test databases**

Run:
```
cd backend && alembic upgrade head
DATABASE_URL=$TEST_DATABASE_URL alembic upgrade head
```
Expected: both succeed, no errors.

- [ ] **Step 5: Run the test to verify it passes**

Run: `cd backend && pytest tests/test_integration_migration.py -v`
Expected: 7 passed

- [ ] **Step 6: Commit**

```bash
git add backend/migrations/versions/0010_integration_events.py backend/tests/test_integration_migration.py
git commit -m "feat: add integration_events/integration_clients tables with change-feed trigger"
```

---

# Task 2: Models + OAuth2 client-credentials token endpoint

**Files:**
- Create: `backend/app/models/integration_event.py`
- Create: `backend/app/models/integration_client.py`
- Modify: `backend/app/models/__init__.py`
- Modify: `backend/app/core/security.py`
- Modify: `backend/app/core/config.py`
- Create: `backend/app/schemas/integration.py`
- Create: `backend/app/services/integration_service.py`
- Create: `backend/app/api/integration.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_integration_auth.py`

**Interfaces:**
- Consumes: `hash_password`/`verify_password` (`app.core.security`, existing), `AppError` (`app.api.errors`, existing), `success_response` (`app.schemas.common`, existing)
- Produces: `IntegrationEvent` ORM class (`app.models.integration_event`) — `id: int`, `entity_type: str`, `entity_id: uuid.UUID`, `action: str`, `payload: dict`, `occurred_at: datetime`
- Produces: `IntegrationClient` ORM class (`app.models.integration_client`) — `id: uuid.UUID`, `client_id: str`, `client_secret_hash: str`, `name: str`, `scopes: list[str]`, `is_active: bool`, `last_used_at: datetime | None`, `created_at: datetime`
- Produces: `app.core.security.create_integration_token(client_id: str, scope: str) -> str`
- Produces: `app.core.security.decode_integration_token(token: str) -> dict` — raises `jose.exceptions.JWTError`/`ExpiredSignatureError`; payload has `sub`, `scope`, `typ="integration"`, `exp`
- Produces: `app.services.integration_service.issue_token(db: AsyncSession, client_id: str, client_secret: str) -> tuple[str, int, str]` — returns `(access_token, expires_in_seconds, scope)`, raises `AppError(401, "INVALID_CLIENT", ...)`
- Produces: route `POST /api/integration/oauth/token`

- [ ] **Step 1: Write `backend/app/models/integration_event.py`**

```python
import uuid
from datetime import datetime

from sqlalchemy import BigInteger, String
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class IntegrationEvent(Base):
    __tablename__ = "integration_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(30), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    action: Mapped[str] = mapped_column(String(10), nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
```

- [ ] **Step 2: Write `backend/app/models/integration_client.py`**

```python
import uuid
from datetime import datetime

from sqlalchemy import ARRAY, Boolean, String
from sqlalchemy.dialects.postgresql import TIMESTAMP, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class IntegrationClient(Base):
    __tablename__ = "integration_clients"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    client_id: Mapped[str] = mapped_column(String(100), nullable=False)
    client_secret_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    scopes: Mapped[list[str]] = mapped_column(ARRAY(String), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False)
    last_used_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
```

- [ ] **Step 3: Register both models in `backend/app/models/__init__.py`**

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
from app.models.kiosk_token import KioskToken
from app.models.visitor_log import VisitorLog
from app.models.checkin_location import CheckinLocation
from app.models.leave_type import LeaveType
from app.models.leave_allocation import LeaveAllocation
from app.models.leave_request import LeaveRequest
from app.models.holiday import Holiday
from app.models.integration_event import IntegrationEvent
from app.models.integration_client import IntegrationClient

__all__ = [
    "Company", "Office", "Shift", "Department", "Employee", "RefreshToken",
    "Device", "DeviceEvent", "DeviceCommand", "AttendanceRecord", "AuditLog",
    "KioskToken", "VisitorLog", "CheckinLocation",
    "LeaveType", "LeaveAllocation", "LeaveRequest", "Holiday",
    "IntegrationEvent", "IntegrationClient",
]
```

- [ ] **Step 4: Write the failing test `backend/tests/test_integration_auth.py`**

```python
import uuid

import pytest
from sqlalchemy import text

from app.core.security import decode_integration_token, hash_password


async def _insert_integration_client(
    db_session, client_id="fuwa-integration-hub", secret="Secret@123", is_active=True, scopes=None
):
    scopes = scopes if scopes is not None else ["hr:read"]
    client_uuid = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO integration_clients (id, client_id, client_secret_hash, name, scopes, is_active) "
            "VALUES (:id, :client_id, :hash, 'Fuwa Integration Hub', :scopes, :is_active)"
        ),
        {"id": client_uuid, "client_id": client_id, "hash": hash_password(secret), "scopes": scopes, "is_active": is_active},
    )
    await db_session.commit()
    return client_uuid


@pytest.mark.asyncio
async def test_issue_token_with_valid_credentials(client, db_session):
    await _insert_integration_client(db_session)

    response = await client.post(
        "/api/integration/oauth/token",
        json={"client_id": "fuwa-integration-hub", "client_secret": "Secret@123", "grant_type": "client_credentials"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["token_type"] == "bearer"
    assert body["data"]["expires_in"] == 3600
    assert body["data"]["scope"] == "hr:read"
    payload = decode_integration_token(body["data"]["access_token"])
    assert payload["sub"] == "fuwa-integration-hub"
    assert payload["typ"] == "integration"


@pytest.mark.asyncio
async def test_issue_token_wrong_secret_returns_401(client, db_session):
    await _insert_integration_client(db_session)

    response = await client.post(
        "/api/integration/oauth/token",
        json={"client_id": "fuwa-integration-hub", "client_secret": "WrongSecret", "grant_type": "client_credentials"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CLIENT"


@pytest.mark.asyncio
async def test_issue_token_unknown_client_id_returns_401(client, db_session):
    response = await client.post(
        "/api/integration/oauth/token",
        json={"client_id": "nobody", "client_secret": "x", "grant_type": "client_credentials"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CLIENT"


@pytest.mark.asyncio
async def test_issue_token_inactive_client_returns_401(client, db_session):
    await _insert_integration_client(db_session, is_active=False)

    response = await client.post(
        "/api/integration/oauth/token",
        json={"client_id": "fuwa-integration-hub", "client_secret": "Secret@123", "grant_type": "client_credentials"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CLIENT"
```

- [ ] **Step 5: Run the test to verify it fails**

Run: `cd backend && pytest tests/test_integration_auth.py -v`
Expected: FAIL with `ModuleNotFoundError` (`app.core.security` has no `decode_integration_token`) or `404 Not Found`

- [ ] **Step 6: Add `integration_token_expire_seconds` to `backend/app/core/config.py`**

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    test_database_url: str = ""
    redis_url: str = "redis://redis:6379/0"
    secret_key: str
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    integration_token_expire_seconds: int = 3600
    app_env: str = "development"
    debug: bool = False
    frontend_origin: str = "http://localhost:5173"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_use_tls: bool = True


settings = Settings()
```

- [ ] **Step 7: Add `create_integration_token`/`decode_integration_token` to `backend/app/core/security.py`**

```python
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from jose import jwt
from jose.exceptions import JWTError
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], bcrypt__rounds=12, deprecated="auto")


def hash_password(plain: str) -> str:
    return pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_access_token(employee_id: str, role: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": employee_id, "role": role, "exp": expire}
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def decode_access_token(token: str) -> dict:
    return jwt.decode(token, settings.secret_key, algorithms=["HS256"])


def generate_refresh_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(48)
    hashed = hashlib.sha256(raw.encode()).hexdigest()
    return raw, hashed


def create_integration_token(client_id: str, scope: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(seconds=settings.integration_token_expire_seconds)
    payload = {"sub": client_id, "scope": scope, "typ": "integration", "exp": expire}
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def decode_integration_token(token: str) -> dict:
    payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    if payload.get("typ") != "integration":
        raise JWTError("Không phải integration token")
    return payload
```

- [ ] **Step 8: Write `backend/app/schemas/integration.py`**

```python
from pydantic import BaseModel


class IntegrationTokenRequest(BaseModel):
    client_id: str
    client_secret: str
    grant_type: str
```

- [ ] **Step 9: Write `backend/app/services/integration_service.py`**

```python
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.core.config import settings
from app.core.security import create_integration_token, hash_password, verify_password
from app.models.integration_client import IntegrationClient

_DUMMY_CLIENT_SECRET_HASH = hash_password("timing-attack-mitigation-dummy-secret")


async def issue_token(db: AsyncSession, client_id: str, client_secret: str) -> tuple[str, int, str]:
    result = await db.execute(
        select(IntegrationClient).where(
            IntegrationClient.client_id == client_id, IntegrationClient.is_active == True  # noqa: E712
        )
    )
    integration_client = result.scalar_one_or_none()

    secret_hash_to_check = (
        integration_client.client_secret_hash if integration_client is not None else _DUMMY_CLIENT_SECRET_HASH
    )
    secret_is_valid = verify_password(client_secret, secret_hash_to_check)

    if integration_client is None or not secret_is_valid:
        raise AppError(401, "INVALID_CLIENT", "client_id hoặc client_secret không đúng")

    scope = " ".join(integration_client.scopes)
    access_token = create_integration_token(integration_client.client_id, scope)

    await db.execute(
        update(IntegrationClient)
        .where(IntegrationClient.id == integration_client.id)
        .values(last_used_at=datetime.now(timezone.utc))
    )
    await db.commit()

    return access_token, settings.integration_token_expire_seconds, scope
```

- [ ] **Step 10: Write `backend/app/api/integration.py`**

```python
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.schemas.common import success_response
from app.schemas.integration import IntegrationTokenRequest
from app.services import integration_service

router = APIRouter(prefix="/api/integration", tags=["integration"])


@router.post("/oauth/token")
async def issue_token(payload: IntegrationTokenRequest, db: AsyncSession = Depends(get_db)):
    access_token, expires_in, scope = await integration_service.issue_token(
        db, payload.client_id, payload.client_secret
    )
    return success_response(
        {"access_token": access_token, "token_type": "bearer", "expires_in": expires_in, "scope": scope}
    )
```

- [ ] **Step 11: Register the router in `backend/app/main.py`**

Add the import alongside the other router imports:

```python
from app.api.integration import router as integration_router
```

Add the include alongside the other `app.include_router(...)` calls (after `app.include_router(settings_router)`):

```python
app.include_router(integration_router)
```

- [ ] **Step 12: Run the test to verify it passes**

Run: `cd backend && pytest tests/test_integration_auth.py -v`
Expected: 4 passed

- [ ] **Step 13: Commit**

```bash
git add backend/app/models/integration_event.py backend/app/models/integration_client.py backend/app/models/__init__.py backend/app/core/security.py backend/app/core/config.py backend/app/schemas/integration.py backend/app/services/integration_service.py backend/app/api/integration.py backend/app/main.py backend/tests/test_integration_auth.py
git commit -m "feat: add OAuth2 client-credentials token endpoint for integration API"
```

---

# Task 3: Events endpoint + integration auth dependency

**Files:**
- Modify: `backend/app/api/deps.py`
- Modify: `backend/app/services/integration_service.py`
- Modify: `backend/app/api/integration.py`
- Modify: `docs/decisions.md`
- Test: `backend/tests/test_integration_events.py`

**Interfaces:**
- Consumes: `decode_integration_token` (Task 2), `IntegrationEvent` model (Task 2)
- Produces: `app.api.deps.get_current_integration_client(...)` dependency — returns `{"client_id": str, "scope": str}`, raises `AppError(401, "TOKEN_EXPIRED"/"INVALID_TOKEN", ...)` or `AppError(403, "FORBIDDEN", ...)` if `hr:read` scope missing
- Produces: `app.services.integration_service.list_events(db: AsyncSession, after_id: int, limit: int) -> tuple[list[IntegrationEvent], bool]` — returns `(events, has_more)`, ordered ascending by `id`
- Produces: route `GET /api/integration/events`

**Gap found while writing this task's tests** (log to `docs/decisions.md` in Step 6, see rationale there): `get_current_employee` in `app/api/deps.py` reads `payload["role"]` directly. An integration token is signed with the same `SECRET_KEY` and would decode successfully via `decode_access_token` (same secret/algorithm), but has no `"role"` claim — so a leaked integration token replayed against any employee-JWT-protected route would crash with an unhandled `KeyError` (500) instead of a clean `401`. Fixed in Step 3 below.

- [ ] **Step 1: Write the failing test `backend/tests/test_integration_events.py`**

```python
import uuid

import pytest
from sqlalchemy import text

from app.core.security import create_access_token, hash_password


async def _insert_integration_client(
    db_session, client_id="fuwa-integration-hub", secret="Secret@123", is_active=True, scopes=None
):
    scopes = scopes if scopes is not None else ["hr:read"]
    client_uuid = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO integration_clients (id, client_id, client_secret_hash, name, scopes, is_active) "
            "VALUES (:id, :client_id, :hash, 'Fuwa Integration Hub', :scopes, :is_active)"
        ),
        {"id": client_uuid, "client_id": client_id, "hash": hash_password(secret), "scopes": scopes, "is_active": is_active},
    )
    await db_session.commit()
    return client_uuid


async def _get_integration_token(client, db_session):
    await _insert_integration_client(db_session)
    response = await client.post(
        "/api/integration/oauth/token",
        json={"client_id": "fuwa-integration-hub", "client_secret": "Secret@123", "grant_type": "client_credentials"},
    )
    return response.json()["data"]["access_token"]


@pytest.mark.asyncio
async def test_events_without_auth_header_returns_401(client, db_session):
    response = await client.get("/api/integration/events")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_events_with_employee_jwt_returns_401(client, db_session):
    employee_token = create_access_token(str(uuid.uuid4()), "HR")
    response = await client.get("/api/integration/events", headers={"Authorization": f"Bearer {employee_token}"})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_integration_token_against_employee_route_returns_401_not_500(client, db_session):
    token = await _get_integration_token(client, db_session)
    response = await client.get("/api/employees", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_events_returns_new_department_insert_event(client, db_session):
    token = await _get_integration_token(client, db_session)
    dept_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO departments (id, name) VALUES (:id, 'Events Test Dept')"), {"id": dept_id}
    )
    await db_session.commit()

    response = await client.get(
        "/api/integration/events", params={"after_id": 0, "limit": 2000},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()
    matching = [e for e in body["data"] if e["entity_type"] == "department" and e["entity_id"] == dept_id]
    assert len(matching) == 1
    assert matching[0]["action"] == "insert"
    assert matching[0]["payload"]["name"] == "Events Test Dept"


@pytest.mark.asyncio
async def test_events_pagination_has_more_and_next_after_id(client, db_session):
    token = await _get_integration_token(client, db_session)
    for i in range(3):
        await db_session.execute(
            text("INSERT INTO departments (id, name) VALUES (:id, :name)"),
            {"id": str(uuid.uuid4()), "name": f"Page Dept {i}"},
        )
    await db_session.commit()

    page1 = await client.get(
        "/api/integration/events", params={"after_id": 0, "limit": 2},
        headers={"Authorization": f"Bearer {token}"},
    )
    body1 = page1.json()
    assert len(body1["data"]) == 2
    assert body1["meta"]["has_more"] is True
    next_cursor = body1["meta"]["next_after_id"]

    page2 = await client.get(
        "/api/integration/events", params={"after_id": next_cursor, "limit": 2},
        headers={"Authorization": f"Bearer {token}"},
    )
    body2 = page2.json()
    page1_ids = {e["id"] for e in body1["data"]}
    page2_ids = {e["id"] for e in body2["data"]}
    assert page1_ids.isdisjoint(page2_ids)
    assert all(eid > next_cursor for eid in page2_ids)


@pytest.mark.asyncio
async def test_events_after_id_beyond_max_returns_empty(client, db_session):
    token = await _get_integration_token(client, db_session)
    response = await client.get(
        "/api/integration/events", params={"after_id": 9_999_999_999}, headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json()["data"] == []
    assert response.json()["meta"]["has_more"] is False


@pytest.mark.asyncio
async def test_events_negative_after_id_returns_422(client, db_session):
    token = await _get_integration_token(client, db_session)
    response = await client.get(
        "/api/integration/events", params={"after_id": -1}, headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 422
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `cd backend && pytest tests/test_integration_events.py -v`
Expected: FAIL — `404 Not Found` (no `/api/integration/events` route yet) on most tests; `test_integration_token_against_employee_route_returns_401_not_500` fails with `500 Internal Server Error` (this is the bug described above, reproduced)

- [ ] **Step 3: Fix `get_current_employee` in `backend/app/api/deps.py`, and add `get_current_integration_client`**

```python
from fastapi import Cookie, Depends, Header
from jose.exceptions import ExpiredSignatureError, JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.core.redis_client import get_redis
from app.core.security import decode_access_token, decode_integration_token
from app.db.deps import get_db
from app.models.kiosk_token import KioskToken
from app.services.auth_service import is_token_blacklisted
from app.services.kiosk_service import validate_and_touch_kiosk_token


async def get_current_employee(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise AppError(401, "TOKEN_EXPIRED", "Thiếu hoặc sai định dạng Authorization header")

    token = authorization.removeprefix("Bearer ").strip()

    if await is_token_blacklisted(get_redis(), token):
        raise AppError(401, "TOKEN_REVOKED", "Token đã bị revoke (logout)")

    try:
        payload = decode_access_token(token)
    except ExpiredSignatureError:
        raise AppError(401, "TOKEN_EXPIRED", "JWT token đã hết hạn")
    except JWTError:
        raise AppError(401, "TOKEN_EXPIRED", "Token không hợp lệ")

    role = payload.get("role")
    if role is None:
        # A token signed with our SECRET_KEY but without a "role" claim -- e.g. an
        # integration client-credentials token (see app.core.security.create_integration_token)
        # replayed against an employee route. Reject cleanly instead of crashing on
        # payload["role"] below.
        raise AppError(401, "TOKEN_EXPIRED", "Token không hợp lệ")

    return {"id": payload["sub"], "role": role, "raw_token": token}


def require_role(*roles: str):
    async def _dependency(current: dict = Depends(get_current_employee)) -> dict:
        if current["role"] not in roles:
            raise AppError(403, "FORBIDDEN", "Token hợp lệ nhưng role không đủ quyền")
        return current

    return _dependency


async def get_kiosk_context(
    fuwa_kiosk_token: str | None = Cookie(default=None), db: AsyncSession = Depends(get_db)
) -> KioskToken:
    return await validate_and_touch_kiosk_token(db, fuwa_kiosk_token)


async def get_current_integration_client(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise AppError(401, "TOKEN_EXPIRED", "Thiếu hoặc sai định dạng Authorization header")

    token = authorization.removeprefix("Bearer ").strip()

    try:
        payload = decode_integration_token(token)
    except ExpiredSignatureError:
        raise AppError(401, "TOKEN_EXPIRED", "Integration token đã hết hạn")
    except JWTError:
        raise AppError(401, "INVALID_TOKEN", "Integration token không hợp lệ")

    scope = payload.get("scope", "")
    if "hr:read" not in scope.split():
        raise AppError(403, "FORBIDDEN", "Token không có scope hr:read")

    return {"client_id": payload["sub"], "scope": scope}
```

- [ ] **Step 4: Add `list_events` to `backend/app/services/integration_service.py`**

Replace the full file content (adds the `IntegrationEvent` import and the new `list_events` function below `issue_token`, which is unchanged from Task 2):

```python
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.core.config import settings
from app.core.security import create_integration_token, hash_password, verify_password
from app.models.integration_client import IntegrationClient
from app.models.integration_event import IntegrationEvent

_DUMMY_CLIENT_SECRET_HASH = hash_password("timing-attack-mitigation-dummy-secret")


async def issue_token(db: AsyncSession, client_id: str, client_secret: str) -> tuple[str, int, str]:
    result = await db.execute(
        select(IntegrationClient).where(
            IntegrationClient.client_id == client_id, IntegrationClient.is_active == True  # noqa: E712
        )
    )
    integration_client = result.scalar_one_or_none()

    secret_hash_to_check = (
        integration_client.client_secret_hash if integration_client is not None else _DUMMY_CLIENT_SECRET_HASH
    )
    secret_is_valid = verify_password(client_secret, secret_hash_to_check)

    if integration_client is None or not secret_is_valid:
        raise AppError(401, "INVALID_CLIENT", "client_id hoặc client_secret không đúng")

    scope = " ".join(integration_client.scopes)
    access_token = create_integration_token(integration_client.client_id, scope)

    await db.execute(
        update(IntegrationClient)
        .where(IntegrationClient.id == integration_client.id)
        .values(last_used_at=datetime.now(timezone.utc))
    )
    await db.commit()

    return access_token, settings.integration_token_expire_seconds, scope


async def list_events(db: AsyncSession, after_id: int, limit: int) -> tuple[list[IntegrationEvent], bool]:
    result = await db.execute(
        select(IntegrationEvent)
        .where(IntegrationEvent.id > after_id)
        .order_by(IntegrationEvent.id.asc())
        .limit(limit + 1)
    )
    rows = list(result.scalars().all())
    has_more = len(rows) > limit
    return rows[:limit], has_more
```

- [ ] **Step 5: Add the `/events` route to `backend/app/api/integration.py`** (append below the token route)

```python
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_integration_client
from app.db.deps import get_db
from app.schemas.common import success_response
from app.schemas.integration import IntegrationTokenRequest
from app.services import integration_service

router = APIRouter(prefix="/api/integration", tags=["integration"])


@router.post("/oauth/token")
async def issue_token(payload: IntegrationTokenRequest, db: AsyncSession = Depends(get_db)):
    access_token, expires_in, scope = await integration_service.issue_token(
        db, payload.client_id, payload.client_secret
    )
    return success_response(
        {"access_token": access_token, "token_type": "bearer", "expires_in": expires_in, "scope": scope}
    )


@router.get("/events")
async def get_events(
    after_id: int = Query(default=0, ge=0),
    limit: int = Query(default=500, ge=1, le=2000),
    current: dict = Depends(get_current_integration_client),
    db: AsyncSession = Depends(get_db),
):
    events, has_more = await integration_service.list_events(db, after_id, limit)
    data = [
        {
            "id": e.id,
            "entity_type": e.entity_type,
            "entity_id": str(e.entity_id),
            "action": e.action,
            "payload": e.payload,
            "occurred_at": e.occurred_at.isoformat(),
        }
        for e in events
    ]
    next_after_id = events[-1].id if events else after_id
    return {
        "success": True,
        "data": data,
        "meta": {"count": len(data), "next_after_id": next_after_id, "has_more": has_more},
    }
```

This replaces the entire file content from Task 2 (the `/oauth/token` route is unchanged, just re-shown here for the full-file diff).

- [ ] **Step 6: Log the gap in `docs/decisions.md`**

Append to the `## Log` section:

```
[2026-08-05] [backend, security] Gap: Integration API (Task 3, đọc `docs/superpowers/plans/2026-08-05-integration-hub-attendance-api.md`) thêm `create_integration_token`/`decode_integration_token` ký cùng `SECRET_KEY` với JWT user login. Phát hiện khi viết test `test_integration_token_against_employee_route_returns_401_not_500`: `get_current_employee` (`app/api/deps.py`) đọc `payload["role"]` trực tiếp không qua `.get()` — integration token decode thành công qua `decode_access_token` (cùng secret) nhưng không có claim `"role"`, dẫn tới `KeyError` không bắt được (500) thay vì 401 sạch nếu token integration bị dùng nhầm/replay vào route employee. → Decision: Đổi `get_current_employee` dùng `payload.get("role")`, nếu `None` thì raise `AppError(401, "TOKEN_EXPIRED", ...)` giống các nhánh lỗi JWT khác — không ảnh hưởng JWT user thật (luôn có `role`), chỉ chặn thêm trường hợp token sai loại.
```

- [ ] **Step 7: Run the test to verify it passes**

Run: `cd backend && pytest tests/test_integration_events.py -v`
Expected: 7 passed

- [ ] **Step 8: Run the full backend test suite to confirm no regression from the `get_current_employee` change**

Run: `cd backend && pytest -v`
Expected: all tests pass (in particular every existing test that uses `get_current_employee`/`require_role` — the change only adds a new rejection path for tokens missing `role`, real employee JWTs are unaffected)

- [ ] **Step 9: Commit**

```bash
git add backend/app/api/deps.py backend/app/services/integration_service.py backend/app/api/integration.py backend/tests/test_integration_events.py docs/decisions.md
git commit -m "feat: add GET /api/integration/events cursor-paginated change feed"
```

---

# Task 4: Retention purge job

**Files:**
- Create: `backend/app/jobs/purge_integration_events.py`
- Modify: `backend/app/jobs/scheduler_registration.py`
- Test: `backend/tests/test_integration_purge_job.py`

**Interfaces:**
- Produces: `app.jobs.purge_integration_events.purge_integration_events(session_factory=None, now: datetime | None = None) -> int` — deletes `integration_events` rows with `occurred_at` older than 90 days, returns count deleted

- [ ] **Step 1: Write the failing test `backend/tests/test_integration_purge_job.py`**

```python
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app.db.sync_session import sync_test_engine


@pytest.fixture
def sync_session_factory():
    connection = sync_test_engine.connect()
    trans = connection.begin()
    factory = sessionmaker(bind=connection, join_transaction_mode="create_savepoint")
    yield factory
    trans.rollback()
    connection.close()


def _insert_event(factory, occurred_at):
    db = factory()
    result = db.execute(
        text(
            "INSERT INTO integration_events (entity_type, entity_id, action, payload, occurred_at) "
            "VALUES ('department', :eid, 'insert', '{}'::jsonb, :occurred_at) RETURNING id"
        ),
        {"eid": uuid.uuid4(), "occurred_at": occurred_at},
    )
    event_id = result.scalar_one()
    db.commit()
    db.close()
    return event_id


def test_deletes_events_older_than_90_days(sync_session_factory):
    from app.jobs.purge_integration_events import purge_integration_events

    now = datetime(2026, 8, 5, tzinfo=timezone.utc)
    old_id = _insert_event(sync_session_factory, now - timedelta(days=91))

    purge_integration_events(session_factory=sync_session_factory, now=now)

    db = sync_session_factory()
    row = db.execute(text("SELECT id FROM integration_events WHERE id = :id"), {"id": old_id}).fetchone()
    db.close()
    assert row is None


def test_keeps_events_within_90_days(sync_session_factory):
    from app.jobs.purge_integration_events import purge_integration_events

    now = datetime(2026, 8, 5, tzinfo=timezone.utc)
    recent_id = _insert_event(sync_session_factory, now - timedelta(days=10))

    purge_integration_events(session_factory=sync_session_factory, now=now)

    db = sync_session_factory()
    row = db.execute(text("SELECT id FROM integration_events WHERE id = :id"), {"id": recent_id}).fetchone()
    db.close()
    assert row is not None


def test_returns_count_of_deleted_rows(sync_session_factory):
    from app.jobs.purge_integration_events import purge_integration_events

    now = datetime(2026, 8, 5, tzinfo=timezone.utc)
    _insert_event(sync_session_factory, now - timedelta(days=100))
    _insert_event(sync_session_factory, now - timedelta(days=95))
    _insert_event(sync_session_factory, now - timedelta(days=10))

    deleted_count = purge_integration_events(session_factory=sync_session_factory, now=now)

    assert deleted_count == 2
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `cd backend && pytest tests/test_integration_purge_job.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.jobs.purge_integration_events'`

- [ ] **Step 3: Write `backend/app/jobs/purge_integration_events.py`**

```python
from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from app.db.sync_session import SyncSessionLocal

RETENTION_DAYS = 90


def purge_integration_events(session_factory=None, now: datetime | None = None) -> int:
    session_factory = session_factory or SyncSessionLocal
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=RETENTION_DAYS)

    with session_factory() as db:
        result = db.execute(text("DELETE FROM integration_events WHERE occurred_at < :cutoff"), {"cutoff": cutoff})
        db.commit()
        return result.rowcount
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `cd backend && pytest tests/test_integration_purge_job.py -v`
Expected: 3 passed

- [ ] **Step 5: Register the job in `backend/app/jobs/scheduler_registration.py`**

```python
import redis
from rq_scheduler import Scheduler

from app.core.config import settings
from app.jobs.finalize_daily_attendance import finalize_daily_attendance
from app.jobs.purge_integration_events import purge_integration_events

# 23:59 Asia/Ho_Chi_Minh = 16:59 UTC. Vietnam has no DST, so this fixed offset never drifts
# (same reasoning as frontend/src/lib/time.js's VN_OFFSET_MS).
FINALIZE_CRON_UTC = "59 16 * * *"
# 00:30 Asia/Ho_Chi_Minh = 17:30 UTC (previous day) -- runs after finalize_daily_attendance
# so the two daily background jobs don't contend for the same DB connections at once.
PURGE_CRON_UTC = "30 17 * * *"

_FINALIZE_FUNC_NAME = "app.jobs.finalize_daily_attendance.finalize_daily_attendance"
_PURGE_FUNC_NAME = "app.jobs.purge_integration_events.purge_integration_events"


def get_scheduler() -> Scheduler:
    return Scheduler(connection=redis.from_url(settings.redis_url))


def register(scheduler: Scheduler | None = None) -> None:
    scheduler = scheduler or get_scheduler()
    # Idempotent: cancel any previously-registered instance of these exact jobs before
    # re-registering, so restarting the scheduler container doesn't accumulate duplicates.
    for job in scheduler.get_jobs():
        if job.func_name in (_FINALIZE_FUNC_NAME, _PURGE_FUNC_NAME):
            scheduler.cancel(job)
    scheduler.cron(FINALIZE_CRON_UTC, func=finalize_daily_attendance, repeat=None, timeout=600)
    scheduler.cron(PURGE_CRON_UTC, func=purge_integration_events, repeat=None, timeout=600)


if __name__ == "__main__":
    register()
    print("finalize_daily_attendance registered: 23:59 Asia/Ho_Chi_Minh (cron 59 16 * * * UTC)")
    print("purge_integration_events registered: 00:30 Asia/Ho_Chi_Minh (cron 30 17 * * * UTC)")
```

- [ ] **Step 6: Commit**

```bash
git add backend/app/jobs/purge_integration_events.py backend/app/jobs/scheduler_registration.py backend/tests/test_integration_purge_job.py
git commit -m "feat: add integration_events 90-day retention purge job"
```

---

# Task 5: Integration client provisioning script

**Files:**
- Create: `backend/app/scripts/create_integration_client.py`
- Test: `backend/tests/test_create_integration_client.py`

**Interfaces:**
- Produces: `app.scripts.create_integration_client.create_integration_client(db: AsyncSession, name: str, client_id: str, scopes: list[str]) -> tuple[IntegrationClient, str]` — returns `(client, raw_secret)`; the raw secret exists only in memory for this one call (only the hash is persisted), raises `AppError(409, "CLIENT_ID_EXISTS", ...)` on duplicate `client_id`
- Produces: CLI `python -m app.scripts.create_integration_client --name "..." --client-id "..." --scopes "hr:read"`

- [ ] **Step 1: Write the failing test `backend/tests/test_create_integration_client.py`**

```python
import pytest
from sqlalchemy import select

from app.core.security import verify_password
from app.models.integration_client import IntegrationClient
from app.scripts.create_integration_client import create_integration_client


@pytest.mark.asyncio
async def test_create_integration_client_hashes_secret_and_persists(db_session):
    integration_client, raw_secret = await create_integration_client(
        db_session, name="Fuwa Integration Hub", client_id="fuwa-integration-hub", scopes=["hr:read"]
    )

    assert integration_client.client_id == "fuwa-integration-hub"
    assert integration_client.scopes == ["hr:read"]
    assert integration_client.is_active is True
    assert verify_password(raw_secret, integration_client.client_secret_hash) is True

    result = await db_session.execute(
        select(IntegrationClient).where(IntegrationClient.client_id == "fuwa-integration-hub")
    )
    assert result.scalar_one().name == "Fuwa Integration Hub"


@pytest.mark.asyncio
async def test_create_integration_client_duplicate_client_id_raises_app_error(db_session):
    from app.api.errors import AppError

    await create_integration_client(db_session, name="A", client_id="dup-client", scopes=["hr:read"])

    with pytest.raises(AppError) as exc_info:
        await create_integration_client(db_session, name="B", client_id="dup-client", scopes=["hr:read"])
    assert exc_info.value.code == "CLIENT_ID_EXISTS"
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `cd backend && pytest tests/test_create_integration_client.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.scripts.create_integration_client'`

- [ ] **Step 3: Write `backend/app/scripts/create_integration_client.py`**

```python
import argparse
import asyncio
import secrets
import uuid
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.core.security import hash_password
from app.db.base import async_session_factory
from app.models.integration_client import IntegrationClient


async def create_integration_client(
    db: AsyncSession, name: str, client_id: str, scopes: list[str]
) -> tuple[IntegrationClient, str]:
    raw_secret = secrets.token_urlsafe(32)
    integration_client = IntegrationClient(
        id=uuid.uuid4(),
        client_id=client_id,
        client_secret_hash=hash_password(raw_secret),
        name=name,
        scopes=scopes,
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )
    db.add(integration_client)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        if "uq_integration_clients_client_id" in str(exc.orig):
            raise AppError(409, "CLIENT_ID_EXISTS", "client_id đã tồn tại")
        raise
    await db.refresh(integration_client)
    return integration_client, raw_secret


async def _main() -> None:
    parser = argparse.ArgumentParser(description="Tạo integration client mới (vd: cho Fuwa Integration Hub)")
    parser.add_argument("--name", required=True)
    parser.add_argument("--client-id", required=True)
    parser.add_argument("--scopes", default="hr:read", help="Cách nhau bằng dấu phẩy, vd: hr:read")
    args = parser.parse_args()

    scopes = [s.strip() for s in args.scopes.split(",") if s.strip()]

    async with async_session_factory() as session:
        integration_client, raw_secret = await create_integration_client(
            session, args.name, args.client_id, scopes
        )
        print(f"Integration client created: {integration_client.client_id}")
        print(f"client_secret (chỉ hiển thị 1 lần, lưu lại ngay): {raw_secret}")


if __name__ == "__main__":
    asyncio.run(_main())
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `cd backend && pytest tests/test_create_integration_client.py -v`
Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
git add backend/app/scripts/create_integration_client.py backend/tests/test_create_integration_client.py
git commit -m "feat: add CLI script to provision integration clients"
```

---

# Out of scope for this plan (per design spec)

- Code in `F:\integration hub` (`hr_erp_adapter`, Hub-side ERD/Prefect flow) — separate repo, separate team responsibility, consumes this API as documented in the spec.
- Nginx/firewall IP allowlist and rate-limiting for `/api/integration/*` — infrastructure config, not backend code; add to `docs/Deployment_SOP_Fuwa_AMS_v1.0.md` when deploying this feature.
- Multi-client management UI — `integration_clients` schema supports more than one row, but there is no admin UI to list/create/revoke clients beyond the Task 5 CLI script.
