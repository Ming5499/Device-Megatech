# Fuwa AMS — M2 Device Management + ZKTeco Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the hardware integration layer — ZKTeco device management API, the ADMS push-protocol webhook that receives real check-in/check-out events, and the background job that turns raw device events into finalized attendance records. This is the feature the PRD calls "CỐT LÕI phân biệt Fuwa AMS với HR software thông thường" (§4.9).

**Architecture:** FastAPI (async, request path) stays exactly as M1 left it. A new synchronous half is added for the RQ (Redis Queue) worker — RQ jobs are plain synchronous Python callables run by a separate `worker` process, so they use a separate sync SQLAlchemy engine (`psycopg2`) rather than the async engine FastAPI routes use. The ADMS webhook (`/iclock/*`) is a third surface: unauthenticated-by-JWT (devices authenticate via serial number + device_token instead), plain-text responses (not the JSON envelope), living outside `/api`.

**Tech Stack:** Everything from M1 (Python 3.12, FastAPI, SQLAlchemy 2.0 async, Alembic, Redis) plus: `rq` (Redis Queue) for background job processing, `psycopg2-binary` for the RQ worker's synchronous DB access.

## Global Constraints

Everything in `docs/PLAN.md`'s Global Constraints still applies. This milestone adds:

- **ADMS webhook exception to the envelope format:** `/iclock/cdata`, `/iclock/getrequest`, `/iclock/devicecmd` respond with `text/plain` per the ZKTeco ADMS protocol (`docs/HIS_ZKTeco_Fuwa_AMS_v1.0.md` §3) — NOT the `{"success":...}` JSON envelope. This is an intentional protocol requirement, not a violation of the M1 envelope constraint, which applies to `/api/*` routes only.
- **RQ jobs use a separate synchronous DB session** (`app/db/sync_session.py`, `psycopg2` driver) — the "SQLAlchemy 2.0 async style only, no sync ORM calls in request path" constraint from `docs/PLAN.md` applies to FastAPI request-handling code; RQ worker jobs run in a separate OS process outside any FastAPI request, so a sync session there does not violate it.
- **`device_commands.id` is `SERIAL INTEGER`, not UUID** — per `docs/fuwa_ams_erd.sql` §9, because the ADMS protocol requires `CommandID` to be numeric. Already established in M1's ERD; relevant again here since this milestone is the first to write rows into this table.
- **Overnight-shift checkout resolution** (per `docs/decisions.md`, 2026-07-19, `[backend, jobs]`): when processing a `checkout` event for a shift with `is_overnight=true`, if no `attendance_records` row exists for `(employee_id, shift_id, date=event_date)`, retry with `date=event_date - 1 day` before creating a new row.
- **Duplicate/race-safe upsert** (same decisions.md entry): the insert path in `process_device_event` must catch `IntegrityError` on the `uq_attendance_per_shift_day` unique constraint, roll back, re-select, and update instead of leaving the job to crash.
- **`attendance_records` belongs to M2, not M3** (per `docs/decisions.md`, 2026-07-19, `[planning, M2]`): `docs/PLAN.md`'s original "Deferred to Later Milestone Plans" section listed this table under M3 — corrected here since M2's core job cannot function without it. M3 will reuse this table for Dashboard/Calendar/Log UI, not create it.
- No placeholder code, no TODO comments, no stubbed business logic — every task ships working, tested code.

---

# File Structure

```
backend/
  app/
    db/
      sync_session.py            # NEW — sync engine/session for the RQ worker (psycopg2 driver)
    models/
      device.py                  # NEW — Device
      device_event.py            # NEW — DeviceEvent
      device_command.py          # NEW — DeviceCommand (SERIAL PK)
      attendance_record.py       # NEW — AttendanceRecord
    schemas/
      device.py                  # NEW — DeviceCreate, DeviceOut, DeviceEventOut
    services/
      device_service.py          # NEW — device CRUD, ping, command-queue helpers (enqueue_command,
                                  #       sync_device_time, sync_user_to_device)
      attendance_service.py      # NEW — calculate_status(record, shift) — shared by the RQ job now,
                                  #       and by GPS remote check-in / manual entry in later milestones
    api/
      devices.py                 # NEW — /api/devices/* (JWT-protected, DIRECTOR/HR)
      webhook.py                 # NEW — /iclock/* (ADMS protocol, serial-number auth, plain text)
    jobs/
      __init__.py                # NEW
      queue.py                   # NEW — get_queue() RQ Queue singleton (sync redis client)
      process_device_event.py    # NEW — the RQ job: raw event → attendance_record
  migrations/
    versions/
      0002_devices_attendance_schema.py   # NEW — devices, device_events, device_commands,
                                           #       attendance_records + their indexes/triggers
  tests/
    test_devices.py              # NEW
    test_webhook.py              # NEW
    test_process_device_event.py # NEW — calls the job function directly (sync), no RQ worker process
                                  #       needed for unit-level tests; Task 12's smoke test exercises
                                  #       the real worker process separately

docker-compose.yml               # MODIFIED — add `worker` service (same image, `rq worker default`)
backend/requirements.txt         # MODIFIED — add rq, psycopg2-binary
```

**Responsibility boundaries (same rules as M1):** `app/models/*` — ORM only. `app/schemas/*` — Pydantic only. `app/services/*` — business logic, owns `commit()`/`rollback()`. `app/api/*` — HTTP concerns only. `app/jobs/*` is a new category: background-job entry points, run by the `worker` process, not imported by `app/api/*` directly except to call `queue.enqueue(...)`.

---

# Task 1: RQ infrastructure — sync DB session, job queue, worker service

**Files:**
- Modify: `backend/requirements.txt` (add `rq==1.16.2`, `psycopg2-binary==2.9.9`)
- Create: `backend/app/db/sync_session.py`
- Create: `backend/app/jobs/__init__.py`
- Create: `backend/app/jobs/queue.py`
- Modify: `docker-compose.yml` (add `worker` service)
- Test: `backend/tests/test_queue.py`

**Interfaces:**
- Produces: `app.db.sync_session.sync_engine` (SQLAlchemy sync `Engine`, `psycopg2` driver), `app.db.sync_session.SyncSessionLocal` (sync `sessionmaker`)
- Produces: `app.jobs.queue.get_queue() -> rq.Queue` — singleton, bound to a **synchronous** `redis.Redis` connection (not `redis.asyncio`) since RQ requires sync Redis. **Every later task that enqueues a job calls this function.**

- [ ] **Step 1: Add dependencies to `backend/requirements.txt`** (append)

```
rq==1.16.2
psycopg2-binary==2.9.9
```

- [ ] **Step 2: Install and verify**

Run: `cd backend && .venv312/Scripts/python.exe -m pip install rq==1.16.2 psycopg2-binary==2.9.9`
Expected: both install cleanly (psycopg2-binary ships prebuilt wheels, no compiler needed)

- [ ] **Step 3: Write the failing test `backend/tests/test_queue.py`**

```python
from rq import Queue

from app.jobs.queue import get_queue


def test_get_queue_returns_rq_queue_named_default():
    queue = get_queue()
    assert isinstance(queue, Queue)
    assert queue.name == "default"


def test_get_queue_is_a_singleton():
    assert get_queue() is get_queue()
```

- [ ] **Step 4: Run test to verify it fails**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_queue.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.jobs'`

- [ ] **Step 5: Write `backend/app/db/sync_session.py`**

```python
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

# RQ jobs run as plain synchronous callables in a separate worker process — no event loop,
# so they cannot use the async engine from app/db/base.py. This engine talks to the same
# Postgres database via the sync psycopg2 driver instead of asyncpg.
sync_database_url = settings.database_url.replace("postgresql+asyncpg://", "postgresql://")

sync_engine = create_engine(sync_database_url, pool_size=5, max_overflow=0)
SyncSessionLocal = sessionmaker(bind=sync_engine, expire_on_commit=False)
```

- [ ] **Step 6: Write `backend/app/jobs/__init__.py`** (empty file)

- [ ] **Step 7: Write `backend/app/jobs/queue.py`**

```python
import redis
from rq import Queue

from app.core.config import settings

_queue: Queue | None = None


def get_queue() -> Queue:
    global _queue
    if _queue is None:
        conn = redis.from_url(settings.redis_url)
        _queue = Queue("default", connection=conn)
    return _queue
```

- [ ] **Step 8: Run test to verify it passes**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_queue.py -v`
Expected: 2 passed

- [ ] **Step 9: Add the `worker` service to `docker-compose.yml`** — insert after the `backend` service block, before the `volumes:` section

```yaml
  worker:
    build: ./backend
    env_file: .env
    environment:
      DATABASE_URL: ${DATABASE_URL}
      TEST_DATABASE_URL: ${TEST_DATABASE_URL}
      REDIS_URL: ${REDIS_URL}
      SECRET_KEY: ${SECRET_KEY}
    command: rq worker default --url ${REDIS_URL}
    depends_on:
      - postgres
      - redis
```

- [ ] **Step 10: Rebuild and verify the worker container starts**

Run: `docker compose up -d --build worker && docker compose logs worker --tail 20`
Expected: log shows `Worker rq:worker:<id>: started, version X.X.X` and `*** Listening on default...` with no crash/exit

- [ ] **Step 11: Commit**

```bash
git add backend/requirements.txt backend/app/db/sync_session.py backend/app/jobs backend/tests/test_queue.py docker-compose.yml
git commit -m "feat: add RQ infrastructure (sync DB session, job queue, worker service)"
```

---

# Task 2: Migration — devices, device_events, device_commands, attendance_records

**Files:**
- Create: `backend/migrations/versions/0002_devices_attendance_schema.py`
- Test: `backend/tests/test_migration_m2.py`

**Interfaces:**
- Produces: DB tables `devices`, `device_events`, `device_commands`, `attendance_records` exactly matching `docs/fuwa_ams_erd.sql` sections 7-10, plus their indexes (§15) and triggers (§16)

- [ ] **Step 1: Write `backend/migrations/versions/0002_devices_attendance_schema.py`**

Raw SQL copied verbatim from `docs/fuwa_ams_erd.sql` sections 7-10, 15 (relevant indexes), 16 (relevant triggers) — see `docs/decisions.md` (`[planning, M2]`, 2026-07-19) for why `attendance_records` is in this migration rather than a later one.

```python
"""devices, device_events, device_commands, attendance_records schema

Revision ID: 0002
Revises: 0001
Create Date: 2026-07-19

"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE devices (
            id                  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            office_id           UUID         REFERENCES offices(id) ON DELETE SET NULL,
            name                VARCHAR(100) NOT NULL,
            serial_number       VARCHAR(50)  NOT NULL,
            device_token        VARCHAR(64)  NOT NULL,
            ip_address          INET,
            port                INTEGER      NOT NULL DEFAULT 4370
                                             CHECK (port BETWEEN 1 AND 65535),
            firmware_version    VARCHAR(50),
            last_attlog_stamp   INTEGER      NOT NULL DEFAULT 0
                                             CHECK (last_attlog_stamp >= 0),
            last_online_at      TIMESTAMPTZ,
            is_active           BOOLEAN      NOT NULL DEFAULT true,
            created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            updated_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_devices_serial UNIQUE (serial_number),
            CONSTRAINT uq_devices_token  UNIQUE (device_token)
        )
    """)

    op.execute("""
        CREATE TABLE device_events (
            id               UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            device_id        UUID         NOT NULL REFERENCES devices(id) ON DELETE RESTRICT,
            device_user_id   VARCHAR(50)  NOT NULL,
            event_type       VARCHAR(30)  NOT NULL,
            event_time       TIMESTAMPTZ  NOT NULL,
            verify_mode      VARCHAR(20),
            raw_payload      JSONB        NOT NULL,
            processed        BOOLEAN      NOT NULL DEFAULT false,
            processed_at     TIMESTAMPTZ,
            error            TEXT,
            created_at       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            CONSTRAINT chk_device_events_type CHECK (
                event_type IN ('checkin', 'checkout', 'access_denied', 'device_online', 'device_offline')
            ),
            CONSTRAINT chk_device_events_verify CHECK (
                verify_mode IS NULL
                OR verify_mode IN ('face', 'fingerprint', 'card', 'password', 'unknown')
            )
        )
    """)

    op.execute("""
        CREATE TABLE device_commands (
            id            SERIAL       PRIMARY KEY,
            device_id     UUID         NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
            command_text  TEXT         NOT NULL,
            status        VARCHAR(20)  NOT NULL DEFAULT 'pending',
            result_code   INTEGER,
            result_text   TEXT,
            created_at    TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            sent_at       TIMESTAMPTZ,
            completed_at  TIMESTAMPTZ,
            CONSTRAINT chk_device_commands_status CHECK (
                status IN ('pending', 'sent', 'done', 'error')
            )
        )
    """)

    op.execute("""
        CREATE TABLE attendance_records (
            id                  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            employee_id         UUID         NOT NULL REFERENCES employees(id)     ON DELETE RESTRICT,
            shift_id            UUID         NOT NULL REFERENCES shifts(id)        ON DELETE RESTRICT,
            date                DATE         NOT NULL,
            check_in_time       TIMESTAMPTZ,
            check_out_time      TIMESTAMPTZ,
            status              VARCHAR(20)  NOT NULL DEFAULT 'absent',
            type                VARCHAR(20)  NOT NULL,
            check_in_lat        DECIMAL(10,8),
            check_in_lng        DECIMAL(11,8),
            check_in_accuracy   DECIMAL(8,2),
            source_event_id     UUID         REFERENCES device_events(id) ON DELETE SET NULL,
            note                TEXT,
            created_by          UUID         REFERENCES employees(id) ON DELETE SET NULL,
            created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            updated_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_attendance_per_shift_day UNIQUE (employee_id, shift_id, date),
            CONSTRAINT chk_attendance_status CHECK (
                status IN ('on_time', 'late', 'absent', 'incomplete')
            ),
            CONSTRAINT chk_attendance_type CHECK (
                type IN ('onsite', 'remote', 'manual')
            ),
            CONSTRAINT chk_attendance_times CHECK (
                check_in_time IS NULL
                OR check_out_time IS NULL
                OR check_out_time > check_in_time
            ),
            CONSTRAINT chk_attendance_gps CHECK (
                (check_in_lat IS NULL) = (check_in_lng IS NULL)
            )
        )
    """)

    # ── indexes (docs/fuwa_ams_erd.sql §15) ──
    op.execute("CREATE INDEX idx_att_emp_date ON attendance_records (employee_id, date DESC)")
    op.execute("CREATE INDEX idx_att_date ON attendance_records (date DESC)")
    op.execute("CREATE INDEX idx_att_status_date ON attendance_records (status, date DESC)")
    op.execute("CREATE INDEX idx_att_emp_month ON attendance_records (employee_id, DATE_TRUNC('month', date))")
    op.execute("""
        CREATE INDEX idx_devevt_unprocessed ON device_events (created_at) WHERE processed = false
    """)
    op.execute("CREATE INDEX idx_devevt_device_time ON device_events (device_id, event_time DESC)")
    op.execute("CREATE INDEX idx_devevt_user ON device_events (device_user_id)")
    op.execute("""
        CREATE INDEX idx_devcmd_pending ON device_commands (device_id, created_at) WHERE status = 'pending'
    """)
    op.execute("""
        CREATE INDEX idx_devices_online ON devices (last_online_at DESC) WHERE is_active = true
    """)

    # ── triggers (docs/fuwa_ams_erd.sql §16) ──
    op.execute("""
        CREATE TRIGGER trg_devices_updated_at
            BEFORE UPDATE ON devices
            FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at()
    """)
    op.execute("""
        CREATE TRIGGER trg_attendance_updated_at
            BEFORE UPDATE ON attendance_records
            FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at()
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS attendance_records")
    op.execute("DROP TABLE IF EXISTS device_commands")
    op.execute("DROP TABLE IF EXISTS device_events")
    op.execute("DROP TABLE IF EXISTS devices")
```

- [ ] **Step 2: Write the failing test `backend/tests/test_migration_m2.py`**

```python
import pytest
from sqlalchemy import text


@pytest.mark.asyncio
async def test_m2_tables_exist(db_session):
    result = await db_session.execute(
        text("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
    )
    tables = {row[0] for row in result.fetchall()}
    for expected in ("devices", "device_events", "device_commands", "attendance_records"):
        assert expected in tables


@pytest.mark.asyncio
async def test_attendance_unique_per_employee_shift_day(db_session):
    from sqlalchemy import text as sql
    import uuid

    emp_id = str(uuid.uuid4())
    shift_id = str(uuid.uuid4())
    await db_session.execute(
        sql("INSERT INTO shifts (id, name, start_time, end_time) VALUES (:id, 'T', '08:00', '17:00')"),
        {"id": shift_id},
    )
    await db_session.execute(
        sql(
            "INSERT INTO employees (id, full_name, email, password_hash, role) "
            "VALUES (:id, 'T', 'uniq-test@company.com', 'x', 'EMPLOYEE')"
        ),
        {"id": emp_id},
    )
    await db_session.execute(
        sql(
            "INSERT INTO attendance_records (employee_id, shift_id, date, type) "
            "VALUES (:emp, :shift, '2026-07-20', 'onsite')"
        ),
        {"emp": emp_id, "shift": shift_id},
    )
    with pytest.raises(Exception):
        await db_session.execute(
            sql(
                "INSERT INTO attendance_records (employee_id, shift_id, date, type) "
                "VALUES (:emp, :shift, '2026-07-20', 'manual')"
            ),
            {"emp": emp_id, "shift": shift_id},
        )
        await db_session.flush()
```

- [ ] **Step 3: Run migration and test**

Run:
```
cd backend && .venv312/Scripts/python.exe -m alembic upgrade head
DATABASE_URL=$TEST_DATABASE_URL .venv312/Scripts/python.exe -m alembic upgrade head
.venv312/Scripts/python.exe -m pytest tests/test_migration_m2.py -v
```
(On Windows/Git Bash, set `DATABASE_URL` inline as shown, or export it — `backend/.env` already has `TEST_DATABASE_URL` for pydantic-settings, but Alembic's `env.py` reads `settings.database_url` specifically, so override it on the command line for the test-DB run, matching the pattern from `docs/PLAN.md` Task 2 Step 9.)
Expected: both tests pass — table existence confirmed, UNIQUE constraint rejects the duplicate `(employee_id, shift_id, date)` insert

- [ ] **Step 4: Commit**

```bash
git add backend/migrations/versions/0002_devices_attendance_schema.py backend/tests/test_migration_m2.py
git commit -m "feat: add devices/device_events/device_commands/attendance_records migration"
```

---

# Task 3: SQLAlchemy models — Device, DeviceEvent, DeviceCommand, AttendanceRecord

**Files:**
- Create: `backend/app/models/device.py`
- Create: `backend/app/models/device_event.py`
- Create: `backend/app/models/device_command.py`
- Create: `backend/app/models/attendance_record.py`
- Modify: `backend/app/models/__init__.py`
- Test: `backend/tests/test_m2_models.py`

**Interfaces:**
- Produces: ORM classes `Device`, `DeviceEvent`, `DeviceCommand`, `AttendanceRecord`, all registered in `app.models`
- Note: per `docs/PLAN.md` Task 3's review finding (nullable columns need explicit `nullable=False` when there's no `Mapped[...]` annotation) — every column below uses explicit `nullable=True`/`nullable=False` matching the migration exactly, learned from that earlier mistake

- [ ] **Step 1: Write `backend/app/models/device.py`**

```python
import uuid

from sqlalchemy import Boolean, Integer, String
from sqlalchemy.dialects.postgresql import INET, UUID, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    office_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    serial_number: Mapped[str] = mapped_column(String(50), nullable=False)
    device_token: Mapped[str] = mapped_column(String(64), nullable=False)
    ip_address = mapped_column(INET, nullable=True)
    port: Mapped[int] = mapped_column(Integer, nullable=False)
    firmware_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    last_attlog_stamp: Mapped[int] = mapped_column(Integer, nullable=False)
    last_online_at = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    updated_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
```

- [ ] **Step 2: Write `backend/app/models/device_event.py`**

```python
import uuid

from sqlalchemy import Boolean, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DeviceEvent(Base):
    __tablename__ = "device_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    device_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    device_user_id: Mapped[str] = mapped_column(String(50), nullable=False)
    event_type: Mapped[str] = mapped_column(String(30), nullable=False)
    event_time = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    verify_mode: Mapped[str | None] = mapped_column(String(20), nullable=True)
    raw_payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    processed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    processed_at = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
```

- [ ] **Step 3: Write `backend/app/models/device_command.py`**

```python
from sqlalchemy import Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DeviceCommand(Base):
    __tablename__ = "device_commands"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id = mapped_column(UUID(as_uuid=True), nullable=False)
    command_text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    result_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    result_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    sent_at = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    completed_at = mapped_column(TIMESTAMP(timezone=True), nullable=True)
```

- [ ] **Step 4: Write `backend/app/models/attendance_record.py`**

```python
import uuid
from datetime import date as date_type

from sqlalchemy import Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    employee_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    shift_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    date: Mapped[date_type] = mapped_column(nullable=False)
    check_in_time = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    check_out_time = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    check_in_lat = mapped_column(Numeric(10, 8), nullable=True)
    check_in_lng = mapped_column(Numeric(11, 8), nullable=True)
    check_in_accuracy = mapped_column(Numeric(8, 2), nullable=True)
    source_event_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    updated_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
```

- [ ] **Step 5: Rewrite `backend/app/models/__init__.py` to register the new models** (add to the existing file)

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

__all__ = [
    "Company", "Office", "Shift", "Department", "Employee", "RefreshToken",
    "Device", "DeviceEvent", "DeviceCommand", "AttendanceRecord",
]
```

- [ ] **Step 6: Write the test `backend/tests/test_m2_models.py`**

```python
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import text

from app.models.device import Device


@pytest.mark.asyncio
async def test_device_model_maps_to_devices_table(db_session):
    device_id = uuid.uuid4()
    await db_session.execute(
        text(
            "INSERT INTO devices (id, name, serial_number, device_token, port, last_attlog_stamp, is_active) "
            "VALUES (:id, 'ZKT-Test', 'SN-TEST-001', 'tok123', 4370, 0, true)"
        ),
        {"id": device_id},
    )
    result = await db_session.execute(text("SELECT id FROM devices WHERE id = :id"), {"id": device_id})
    assert result.scalar_one() == device_id

    device = await db_session.get(Device, device_id)
    assert device.name == "ZKT-Test"
    assert device.serial_number == "SN-TEST-001"
    assert device.is_active is True
```

- [ ] **Step 7: Run test to verify it passes**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_m2_models.py -v`
Expected: 1 passed

- [ ] **Step 8: Commit**

```bash
git add backend/app/models backend/tests/test_m2_models.py
git commit -m "feat: add SQLAlchemy models for devices, device_events, device_commands, attendance_records"
```

---

# Task 4: Device schemas + service + GET/POST /api/devices

**Files:**
- Create: `backend/app/schemas/device.py`
- Create: `backend/app/services/device_service.py`
- Create: `backend/app/api/devices.py`
- Modify: `backend/app/main.py` (register `devices_router`)
- Test: `backend/tests/test_devices.py`

**Interfaces:**
- Produces: `app.schemas.device.DeviceOut` (`id, name, serial_number, ip_address, port, office, last_online_at, status, firmware_version`) — `office` is `RefOut | None` reusing `app.schemas.employee.RefOut`; `status` is computed `"online" | "offline"`, not a DB column
- Produces: `app.services.device_service.list_devices(db, is_active=True) -> list[Device]`
- Produces: `app.services.device_service.create_device(db, name, serial_number, office_id, ip_address, port) -> Device` — auto-generates `device_token` via `secrets.token_hex(32)`, raises `AppError(409, "SERIAL_EXISTS", ...)` on duplicate serial
- Produces: `app.services.device_service.get_device_or_404(db, device_id) -> Device` — **reused by every later task in this plan (5-11)**
- Produces: `app.services.device_service.to_device_out(db, device) -> dict` — computes `status`: `"online"` if `last_online_at` is not null and within the last 2 minutes, else `"offline"`

- [ ] **Step 1: Write `backend/app/schemas/device.py`**

```python
from pydantic import BaseModel

from app.schemas.employee import RefOut


class DeviceCreate(BaseModel):
    name: str
    serial_number: str
    office_id: str | None = None
    ip_address: str | None = None
    port: int = 4370


class DeviceOut(BaseModel):
    id: str
    name: str
    serial_number: str
    ip_address: str | None
    port: int
    office: RefOut | None
    last_online_at: str | None
    status: str
    firmware_version: str | None


class DeviceCreateOut(BaseModel):
    id: str
    device_token: str
    setup_instructions: str
```

- [ ] **Step 2: Write the failing test `backend/tests/test_devices.py`**

```python
import uuid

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
    return resp.json()["data"]["access_token"]


@pytest.mark.asyncio
async def test_create_device_generates_token(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")

    response = await client.post(
        "/api/devices",
        json={"name": "ZKT-CongChinh", "serial_number": "ABC12345", "ip_address": "192.168.1.100", "port": 4370},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert len(body["device_token"]) == 64
    assert "setup_instructions" in body


@pytest.mark.asyncio
async def test_create_device_duplicate_serial_returns_409(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")
    await client.post(
        "/api/devices", json={"name": "A", "serial_number": "DUP001"}, headers={"Authorization": f"Bearer {token}"}
    )

    response = await client.post(
        "/api/devices", json={"name": "B", "serial_number": "DUP001"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SERIAL_EXISTS"


@pytest.mark.asyncio
async def test_list_devices_shows_offline_status_by_default(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")
    await client.post(
        "/api/devices", json={"name": "A", "serial_number": "STATUS001"}, headers={"Authorization": f"Bearer {token}"}
    )

    response = await client.get("/api/devices", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    devices = response.json()["data"]
    assert any(d["serial_number"] == "STATUS001" and d["status"] == "offline" for d in devices)


@pytest.mark.asyncio
async def test_list_devices_employee_role_forbidden(client, db_session):
    token = await _login_as(client, db_session, "emp@company.com", role="EMPLOYEE")

    response = await client.get("/api/devices", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403
```

- [ ] **Step 3: Run test to verify it fails**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_devices.py -v`
Expected: FAIL — `404 Not Found`

- [ ] **Step 4: Write `backend/app/services/device_service.py`**

```python
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.models.device import Device
from app.models.office import Office

ONLINE_THRESHOLD = timedelta(minutes=2)


async def list_devices(db: AsyncSession, is_active: bool = True) -> list[Device]:
    result = await db.execute(select(Device).where(Device.is_active == is_active).order_by(Device.name))
    return list(result.scalars().all())


async def create_device(
    db: AsyncSession, name: str, serial_number: str, office_id: str | None, ip_address: str | None, port: int
) -> Device:
    device = Device(
        id=uuid.uuid4(),
        name=name,
        serial_number=serial_number,
        device_token=secrets.token_hex(32),
        office_id=office_id,
        ip_address=ip_address,
        port=port,
        last_attlog_stamp=0,
        is_active=True,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(device)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        if "uq_devices_serial" in str(exc.orig):
            raise AppError(409, "SERIAL_EXISTS", "Serial number đã tồn tại")
        raise
    await db.refresh(device)
    return device


async def get_device_or_404(db: AsyncSession, device_id: str) -> Device:
    device = await db.get(Device, device_id)
    if device is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy thiết bị")
    return device


def _compute_status(device: Device) -> str:
    if device.last_online_at is None:
        return "offline"
    return "online" if datetime.now(timezone.utc) - device.last_online_at < ONLINE_THRESHOLD else "offline"


async def to_device_out(db: AsyncSession, device: Device) -> dict:
    office = None
    if device.office_id:
        office_row = await db.get(Office, device.office_id)
        if office_row:
            office = {"id": str(office_row.id), "name": office_row.name}
    return {
        "id": str(device.id),
        "name": device.name,
        "serial_number": device.serial_number,
        "ip_address": str(device.ip_address) if device.ip_address else None,
        "port": device.port,
        "office": office,
        "last_online_at": device.last_online_at.isoformat() if device.last_online_at else None,
        "status": _compute_status(device),
        "firmware_version": device.firmware_version,
    }
```

- [ ] **Step 5: Write `backend/app/api/devices.py`**

```python
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.deps import get_db
from app.schemas.common import success_response
from app.schemas.device import DeviceCreate
from app.services import device_service

router = APIRouter(prefix="/api/devices", tags=["devices"])


@router.get("")
async def list_devices(
    is_active: bool = True,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    rows = await device_service.list_devices(db, is_active=is_active)
    return success_response([await device_service.to_device_out(db, r) for r in rows])


@router.post("")
async def create_device(
    payload: DeviceCreate,
    current: dict = Depends(require_role("DIRECTOR")),
    db: AsyncSession = Depends(get_db),
):
    device = await device_service.create_device(
        db, payload.name, payload.serial_number, payload.office_id, payload.ip_address, payload.port
    )
    return success_response(
        {
            "id": str(device.id),
            "device_token": device.device_token,
            "setup_instructions": f"Cấu hình ADMS: Server=<domain>, Port=80, Token={device.device_token}",
        }
    )
```

- [ ] **Step 6: Register `devices_router` in `backend/app/main.py`**

```python
from app.api.devices import router as devices_router

app.include_router(devices_router)
```

- [ ] **Step 7: Run test to verify it passes**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_devices.py -v`
Expected: 4 passed

- [ ] **Step 8: Commit**

```bash
git add backend/app/schemas/device.py backend/app/services/device_service.py backend/app/api/devices.py backend/app/main.py backend/tests/test_devices.py
git commit -m "feat: add GET/POST /api/devices"
```

---

# Task 5: POST /api/devices/{id}/ping

Per `docs/API_Doc_Fuwa_AMS_v1.0.md` §6.3: a lightweight TCP reachability check against the device's `ip_address:port` — not a full ZKTeco SDK handshake (this project never opens an SDK connection to the device; devices only ever push to the server, per `docs/HIS_ZKTeco_Fuwa_AMS_v1.0.md` §1.2). "Ping" here means "can we open a TCP socket to it."

**Files:**
- Modify: `backend/app/services/device_service.py` (add `ping_device`)
- Modify: `backend/app/api/devices.py` (add route)
- Modify: `backend/tests/test_devices.py`

**Interfaces:**
- Produces: `app.services.device_service.ping_device(device: Device, timeout: float = 3.0) -> tuple[bool, float | None]` — returns `(reachable, latency_ms)`; `latency_ms` is `None` when unreachable

- [ ] **Step 1: Write the failing tests — append to `backend/tests/test_devices.py`**

```python
import asyncio


@pytest.mark.asyncio
async def test_ping_reachable_device_returns_latency(client, db_session):
    server = await asyncio.start_server(lambda r, w: None, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]

    try:
        token = await _login_as(client, db_session, "director@company.com")
        create_resp = await client.post(
            "/api/devices",
            json={"name": "Local", "serial_number": "PING-OK", "ip_address": "127.0.0.1", "port": port},
            headers={"Authorization": f"Bearer {token}"},
        )
        device_id = create_resp.json()["data"]["id"]

        response = await client.post(f"/api/devices/{device_id}/ping", headers={"Authorization": f"Bearer {token}"})

        assert response.status_code == 200
        body = response.json()["data"]
        assert body["reachable"] is True
        assert body["latency_ms"] >= 0
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_ping_unreachable_device_returns_503(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")
    create_resp = await client.post(
        "/api/devices",
        json={"name": "Nowhere", "serial_number": "PING-FAIL", "ip_address": "127.0.0.1", "port": 1},
        headers={"Authorization": f"Bearer {token}"},
    )
    device_id = create_resp.json()["data"]["id"]

    response = await client.post(f"/api/devices/{device_id}/ping", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 503
    body = response.json()["data"]
    assert body["reachable"] is False
```

Note: `port=1` is a privileged port almost never listening locally, so the OS refuses the connection immediately (`ConnectionRefusedError`) — no need for a long timeout in this test.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_devices.py -k ping -v`
Expected: FAIL — `404 Not Found`

- [ ] **Step 3: Add `ping_device` to `backend/app/services/device_service.py`** (append)

```python
import asyncio
import time


async def ping_device(device: Device, timeout: float = 3.0) -> tuple[bool, float | None]:
    if not device.ip_address:
        return False, None
    start = time.monotonic()
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(str(device.ip_address), device.port), timeout=timeout
        )
        latency_ms = (time.monotonic() - start) * 1000
        writer.close()
        await writer.wait_closed()
        return True, round(latency_ms, 1)
    except (OSError, asyncio.TimeoutError):
        return False, None
```

- [ ] **Step 4: Add the route to `backend/app/api/devices.py`** (append)

```python
from fastapi import Response


@router.post("/{device_id}/ping")
async def ping_device(
    device_id: str,
    response: Response,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    device = await device_service.get_device_or_404(db, device_id)
    reachable, latency_ms = await device_service.ping_device(device)
    if not reachable:
        response.status_code = 503
    return success_response({"reachable": reachable, "latency_ms": latency_ms})
```

Note: this endpoint returns `"success": true` even on `reachable: false` (matching `docs/API_Doc_Fuwa_AMS_v1.0.md` §6.3's documented 503 response shape `{"success":true,"data":{"reachable":false,...}}` — the HTTP 503 reflects the device being unreachable, not an API failure, so the envelope's `success` field stays `true`).

- [ ] **Step 5: Run test to verify it passes**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_devices.py -v`
Expected: 6 passed

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/device_service.py backend/app/api/devices.py backend/tests/test_devices.py
git commit -m "feat: add POST /api/devices/{id}/ping"
```

---

# Task 6: Device command queue (sync-users, sync-time)

Per `docs/HIS_ZKTeco_Fuwa_AMS_v1.0.md` §4: the server never pushes commands directly — it queues rows in `device_commands`, and the device picks them up on its next heartbeat (`getrequest`, built in Task 11). This task builds the queueing side only.

**Files:**
- Modify: `backend/app/services/device_service.py` (add `enqueue_command`, `sync_device_time`, `sync_user_to_device`)
- Modify: `backend/app/api/devices.py` (add `sync-users`, `sync-time` routes)
- Modify: `backend/tests/test_devices.py`

**Interfaces:**
- Produces: `app.services.device_service.enqueue_command(db, device_id, command_text) -> DeviceCommand` — inserts a `pending` row, does NOT commit (caller commits, so multiple commands can be queued in one transaction — used by `sync-users` queueing N commands at once)
- Produces: `app.services.device_service.sync_device_time(db, device_id) -> None` — enqueues one `DATE TIME:...` command using the current server time, commits
- Produces: `app.services.device_service.sync_user_to_device(db, device_id, employee) -> None` — enqueues one `DATA SETUP User...` command for the given employee, does not commit (caller commits after the loop)

- [ ] **Step 1: Write the failing tests — append to `backend/tests/test_devices.py`**

```python
@pytest.mark.asyncio
async def test_sync_time_queues_command(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")
    create_resp = await client.post(
        "/api/devices", json={"name": "A", "serial_number": "SYNC-TIME-01"}, headers={"Authorization": f"Bearer {token}"}
    )
    device_id = create_resp.json()["data"]["id"]

    response = await client.post(
        f"/api/devices/{device_id}/sync-time", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert "command_id" in body
    assert "server_time" in body


@pytest.mark.asyncio
async def test_sync_users_queues_one_command_per_active_employee(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")
    create_resp = await client.post(
        "/api/devices", json={"name": "A", "serial_number": "SYNC-USERS-01"}, headers={"Authorization": f"Bearer {token}"}
    )
    device_id = create_resp.json()["data"]["id"]

    await client.post(
        "/api/employees",
        json={
            "full_name": "Emp A", "email": "empa@company.com", "password": "x", "role": "EMPLOYEE",
            "device_user_id": "10001",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    await client.post(
        "/api/employees",
        json={
            "full_name": "Emp B", "email": "empb@company.com", "password": "x", "role": "EMPLOYEE",
            "device_user_id": "10002",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    response = await client.post(
        f"/api/devices/{device_id}/sync-users", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    # At least the 2 employees just created (director@company.com has no device_user_id, not counted)
    assert response.json()["data"]["queued_commands"] >= 2
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_devices.py -k sync -v`
Expected: FAIL — `404 Not Found`

- [ ] **Step 3: Add command-queue functions to `backend/app/services/device_service.py`** (append)

```python
from app.models.device_command import DeviceCommand
from app.models.employee import Employee


async def enqueue_command(db: AsyncSession, device_id: str, command_text: str) -> DeviceCommand:
    cmd = DeviceCommand(
        device_id=device_id,
        command_text=command_text,
        status="pending",
        created_at=datetime.now(timezone.utc),
    )
    db.add(cmd)
    await db.flush()
    return cmd


async def sync_device_time(db: AsyncSession, device_id: str) -> DeviceCommand:
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    cmd = await enqueue_command(db, device_id, f"DATE TIME:{now_str}")
    await db.commit()
    return cmd


async def sync_user_to_device(db: AsyncSession, device_id: str, employee: Employee) -> DeviceCommand:
    command_text = (
        f"DATA SETUP User\n"
        f"Pin={employee.device_user_id}\tName={employee.full_name}\t"
        f"Password=\tCard=0\tGroup=1\tTimeZone=0\tPrivelege=0\tVerify=0"
    )
    return await enqueue_command(db, device_id, command_text)


async def sync_all_users_to_device(db: AsyncSession, device_id: str) -> int:
    result = await db.execute(
        select(Employee).where(Employee.is_active == True, Employee.device_user_id.is_not(None))  # noqa: E712
    )
    employees = result.scalars().all()
    for employee in employees:
        await sync_user_to_device(db, device_id, employee)
    await db.commit()
    return len(employees)
```

- [ ] **Step 4: Add the routes to `backend/app/api/devices.py`** (append)

```python
@router.post("/{device_id}/sync-time")
async def sync_time(
    device_id: str,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    await device_service.get_device_or_404(db, device_id)
    cmd = await device_service.sync_device_time(db, device_id)
    return success_response({"command_id": cmd.id, "server_time": datetime.now(timezone.utc).isoformat()})


@router.post("/{device_id}/sync-users")
async def sync_users(
    device_id: str,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    await device_service.get_device_or_404(db, device_id)
    count = await device_service.sync_all_users_to_device(db, device_id)
    return success_response({"queued_commands": count, "message": f"{count} lệnh đồng bộ đã được xếp vào queue"})
```

Add `from datetime import datetime, timezone` to the top of `backend/app/api/devices.py` if not already present.

- [ ] **Step 5: Run test to verify it passes**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_devices.py -v`
Expected: 8 passed

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/device_service.py backend/app/api/devices.py backend/tests/test_devices.py
git commit -m "feat: add device command queue (sync-users, sync-time)"
```

---

# Task 7: GET /api/devices/{id}/events (event log)

**Files:**
- Modify: `backend/app/schemas/device.py` (add `DeviceEventOut`)
- Modify: `backend/app/services/device_service.py` (add `list_device_events`)
- Modify: `backend/app/api/devices.py` (add route)
- Modify: `backend/tests/test_devices.py`

**Interfaces:**
- Produces: `app.services.device_service.list_device_events(db, device_id, processed=None, page=1, per_page=50) -> list[DeviceEvent]`

- [ ] **Step 1: Add `DeviceEventOut` to `backend/app/schemas/device.py`** (append)

```python
class DeviceEventOut(BaseModel):
    id: str
    device_user_id: str
    employee_name: str | None
    event_type: str
    event_time: str
    verify_mode: str | None
    processed: bool
```

- [ ] **Step 2: Write the failing test — append to `backend/tests/test_devices.py`**

```python
@pytest.mark.asyncio
async def test_device_events_list_empty_initially(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")
    create_resp = await client.post(
        "/api/devices", json={"name": "A", "serial_number": "EVENTS-01"}, headers={"Authorization": f"Bearer {token}"}
    )
    device_id = create_resp.json()["data"]["id"]

    response = await client.get(
        f"/api/devices/{device_id}/events", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    assert response.json()["data"] == []
```

(Fuller coverage — an event actually appearing here after being pushed — is exercised by Task 12's end-to-end smoke test, once the webhook that creates `device_events` rows exists.)

- [ ] **Step 3: Run test to verify it fails**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_devices.py -k events -v`
Expected: FAIL — `404 Not Found`

- [ ] **Step 4: Add `list_device_events`/`to_device_event_out` to `backend/app/services/device_service.py`** (append)

```python
from app.models.device_event import DeviceEvent


async def list_device_events(
    db: AsyncSession, device_id: str, processed: bool | None = None, page: int = 1, per_page: int = 50
) -> list[DeviceEvent]:
    stmt = select(DeviceEvent).where(DeviceEvent.device_id == device_id)
    if processed is not None:
        stmt = stmt.where(DeviceEvent.processed == processed)
    stmt = stmt.order_by(DeviceEvent.event_time.desc()).offset((page - 1) * per_page).limit(per_page)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def to_device_event_out(db: AsyncSession, event: DeviceEvent) -> dict:
    emp_result = await db.execute(
        select(Employee).where(Employee.device_user_id == event.device_user_id)
    )
    employee = emp_result.scalar_one_or_none()
    return {
        "id": str(event.id),
        "device_user_id": event.device_user_id,
        "employee_name": employee.full_name if employee else None,
        "event_type": event.event_type,
        "event_time": event.event_time.isoformat(),
        "verify_mode": event.verify_mode,
        "processed": event.processed,
    }
```

- [ ] **Step 5: Add the route to `backend/app/api/devices.py`** (append)

```python
@router.get("/{device_id}/events")
async def list_device_events(
    device_id: str,
    processed: bool | None = None,
    page: int = 1,
    per_page: int = 50,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    await device_service.get_device_or_404(db, device_id)
    rows = await device_service.list_device_events(db, device_id, processed=processed, page=page, per_page=per_page)
    return success_response([await device_service.to_device_event_out(db, r) for r in rows])
```

- [ ] **Step 6: Run test to verify it passes**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_devices.py -v`
Expected: 9 passed

- [ ] **Step 7: Commit**

```bash
git add backend/app/schemas/device.py backend/app/services/device_service.py backend/app/api/devices.py backend/tests/test_devices.py
git commit -m "feat: add GET /api/devices/{id}/events"
```

---

# Task 8: ADMS webhook — GET /iclock/cdata (device handshake)

First of 4 ADMS protocol endpoints (`docs/HIS_ZKTeco_Fuwa_AMS_v1.0.md` §3). These live at `/iclock/*` — **not** under `/api`, **not** JSON, **not** JWT-protected (ZKTeco firmware hardcodes these exact paths and cannot send an `Authorization` header). Authentication is the `SN` (serial number) query param matched against `devices.serial_number`.

**Files:**
- Create: `backend/app/api/webhook.py`
- Modify: `backend/app/main.py` (register `webhook_router`, no prefix)
- Test: `backend/tests/test_webhook.py`

**Interfaces:**
- Produces: route `GET /iclock/cdata` — plain-text response, updates `devices.last_online_at`
- Produces: `app.api.webhook.router` — an `APIRouter()` with **no** `prefix` (unlike every other router in this codebase) and **no** `Depends(require_role(...))`/`Depends(get_current_employee)` on any route — device auth is per-route serial-number lookup, not JWT

- [ ] **Step 1: Write the failing test `backend/tests/test_webhook.py`**

```python
import uuid

import pytest
from sqlalchemy import text


async def _insert_device(db_session, serial="ABC12345", token="devtoken123"):
    device_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO devices (id, name, serial_number, device_token, port, last_attlog_stamp, is_active) "
            "VALUES (:id, 'Test Device', :serial, :token, 4370, 0, true)"
        ),
        {"id": device_id, "serial": serial, "token": token},
    )
    await db_session.commit()
    return device_id


@pytest.mark.asyncio
async def test_handshake_known_device_returns_config(client, db_session):
    await _insert_device(db_session, serial="ABC12345")

    response = await client.get("/iclock/cdata", params={"SN": "ABC12345", "options": "all", "pushver": "2.2"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    body = response.text
    assert "GET OPTION FROM: ABC12345" in body
    assert "ATTLOGStamp=0" in body
    assert "Realtime=1" in body


@pytest.mark.asyncio
async def test_handshake_updates_last_online_at(client, db_session):
    device_id = await _insert_device(db_session, serial="ONLINE001")

    await client.get("/iclock/cdata", params={"SN": "ONLINE001"})

    result = await db_session.execute(text("SELECT last_online_at FROM devices WHERE id = :id"), {"id": device_id})
    assert result.scalar_one() is not None


@pytest.mark.asyncio
async def test_handshake_unknown_serial_returns_401(client, db_session):
    response = await client.get("/iclock/cdata", params={"SN": "NOTREGISTERED"})

    assert response.status_code == 401
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_webhook.py -v`
Expected: FAIL — `404 Not Found`

- [ ] **Step 3: Write `backend/app/api/webhook.py`**

```python
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.models.device import Device

router = APIRouter(tags=["webhook"])


async def _get_device_by_serial(db: AsyncSession, sn: str) -> Device | None:
    result = await db.execute(select(Device).where(Device.serial_number == sn, Device.is_active == True))  # noqa: E712
    return result.scalar_one_or_none()


@router.get("/iclock/cdata")
async def device_handshake(SN: str, db: AsyncSession = Depends(get_db)):
    device = await _get_device_by_serial(db, SN)
    if device is None:
        raise HTTPException(status_code=401, detail="Unknown device")

    device.last_online_at = datetime.now(timezone.utc)
    await db.commit()

    response_text = (
        f"GET OPTION FROM: {SN}\n"
        f"ATTLOGStamp={device.last_attlog_stamp}\n"
        f"OPERLOGStamp=9999\n"
        f"ATTPHOTOStamp=0\n"
        f"ErrorDelay=30\n"
        f"Delay=10\n"
        f"TransTimes=00:00;14:05\n"
        f"TransInterval=1\n"
        f"TransFlag=TransData AttLog\n"
        f"TimeZone=7\n"
        f"Realtime=1\n"
        f"Encrypt=None\n"
    )
    return PlainTextResponse(response_text)
```

- [ ] **Step 4: Register `webhook_router` in `backend/app/main.py`** — no prefix, and note FastAPI's built-in `HTTPException` (not the project's `AppError`) is used here deliberately since ADMS responses are plain text, not the JSON error envelope

```python
from app.api.webhook import router as webhook_router

app.include_router(webhook_router)
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_webhook.py -v`
Expected: 3 passed

- [ ] **Step 6: Commit**

```bash
git add backend/app/api/webhook.py backend/app/main.py backend/tests/test_webhook.py
git commit -m "feat: add ADMS webhook device handshake (GET /iclock/cdata)"
```

---

# Task 9: `process_device_event` RQ job — the core hardware-to-attendance pipeline

This is the single most important piece of business logic in M2: turning a raw ATTLOG event into a finalized `attendance_records` row. Read `docs/decisions.md` (2026-07-19/2026-07-20, `[backend, jobs]`, two entries) before starting — this task implements both documented fixes (overnight-checkout date resolution, race-safe upsert) and the ATTLOG timezone-handling fix, none of which are optional simplifications.

**Files:**
- Create: `backend/app/services/attendance_service.py`
- Create: `backend/app/jobs/process_device_event.py`
- Modify: `backend/app/db/sync_session.py` (add a test-only sync session factory)
- Test: `backend/tests/test_process_device_event.py`

**Interfaces:**
- Produces: `app.services.attendance_service.calculate_status(check_in_time, check_out_time, record_date, shift) -> str` — pure function, no DB access, returns `"absent" | "incomplete" | "on_time" | "late"`. Timezone-aware: combines `record_date` + `shift.start_time` as `Asia/Ho_Chi_Minh` local time before comparing against `check_in_time` (already UTC-aware). **Reused by GPS remote check-in in a later milestone — keep it a pure function with no side effects.**
- Produces: `app.jobs.process_device_event.process_device_event(event_id: str, session_factory=None) -> None` — the RQ job entry point. `session_factory` defaults to the real `SyncSessionLocal` (production) but is injectable for tests, which pass a savepoint-wrapped test session factory instead.

- [ ] **Step 1: Write `backend/app/services/attendance_service.py`**

```python
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.models.shift import Shift

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def calculate_status(
    check_in_time: datetime | None, check_out_time: datetime | None, record_date: date, shift: Shift
) -> str:
    if check_in_time is None:
        return "absent"
    if check_out_time is None:
        return "incomplete"

    shift_start_local = datetime.combine(record_date, shift.start_time, tzinfo=VN_TZ)
    deadline = shift_start_local + timedelta(minutes=shift.tolerance_minutes)

    return "on_time" if check_in_time <= deadline else "late"
```

- [ ] **Step 2: Add a test-only sync session factory to `backend/app/db/sync_session.py`** (append)

```python
sync_test_database_url = settings.test_database_url.replace("postgresql+asyncpg://", "postgresql://")
sync_test_engine = create_engine(sync_test_database_url, pool_size=5, max_overflow=0)
```

Add `sync_test_database_url` and `sync_test_engine` right after the existing `sync_engine`/`SyncSessionLocal` definitions — these exist purely so test fixtures can open savepoint-wrapped connections against the TEST database using the same sync (`psycopg2`) driver as the real job, without duplicating the URL-rewrite logic.

- [ ] **Step 3: Write the failing test `backend/tests/test_process_device_event.py`**

```python
import uuid
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app.db.sync_session import sync_test_engine
from app.jobs.process_device_event import process_device_event

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


@pytest.fixture
def sync_session_factory():
    connection = sync_test_engine.connect()
    trans = connection.begin()
    factory = sessionmaker(bind=connection, join_transaction_mode="create_savepoint")
    yield factory
    trans.rollback()
    connection.close()


def _setup_employee_and_shift(
    factory, device_user_id, start_time="08:30", end_time="17:30", tolerance_minutes=10, is_overnight=False
):
    db = factory()
    shift_id = uuid.uuid4()
    emp_id = uuid.uuid4()
    db.execute(
        text(
            "INSERT INTO shifts (id, name, start_time, end_time, tolerance_minutes, is_overnight) "
            "VALUES (:id, 'T', :st, :et, :tol, :overnight)"
        ),
        {"id": shift_id, "st": start_time, "et": end_time, "tol": tolerance_minutes, "overnight": is_overnight},
    )
    db.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, device_user_id, allow_remote, is_active) "
            "VALUES (:id, 'T', :email, 'x', 'EMPLOYEE', :shift_id, :duid, false, true)"
        ),
        {"id": emp_id, "email": f"{device_user_id}@test.com", "shift_id": shift_id, "duid": device_user_id},
    )
    db.commit()
    db.close()
    return emp_id, shift_id


def _insert_device_and_event(factory, device_user_id, event_type, event_time_utc):
    db = factory()
    device_id = uuid.uuid4()
    event_id = uuid.uuid4()
    db.execute(
        text(
            "INSERT INTO devices (id, name, serial_number, device_token, port, last_attlog_stamp, is_active) "
            "VALUES (:id, 'D', :serial, 'tok', 4370, 0, true)"
        ),
        {"id": device_id, "serial": f"SN-{uuid.uuid4().hex[:8]}"},
    )
    db.execute(
        text(
            "INSERT INTO device_events (id, device_id, device_user_id, event_type, event_time, verify_mode, raw_payload, processed) "
            "VALUES (:id, :device_id, :duid, :etype, :etime, 'face', '{}'::jsonb, false)"
        ),
        {"id": event_id, "device_id": device_id, "duid": device_user_id, "etype": event_type, "etime": event_time_utc},
    )
    db.commit()
    db.close()
    return event_id


def test_checkin_before_deadline_creates_on_time_record(sync_session_factory):
    emp_id, _ = _setup_employee_and_shift(sync_session_factory, "60001", start_time="08:30", tolerance_minutes=10)
    checkin_local = datetime(2026, 7, 20, 8, 20, tzinfo=VN_TZ)
    event_id = _insert_device_and_event(sync_session_factory, "60001", "checkin", checkin_local.astimezone(timezone.utc))

    process_device_event(str(event_id), session_factory=sync_session_factory)

    db = sync_session_factory()
    row = db.execute(
        text("SELECT status, check_in_time FROM attendance_records WHERE employee_id = :id"), {"id": emp_id}
    ).fetchone()
    assert row.status == "on_time"
    db.close()


def test_checkin_after_deadline_creates_late_record(sync_session_factory):
    emp_id, _ = _setup_employee_and_shift(sync_session_factory, "60002", start_time="08:30", tolerance_minutes=10)
    checkin_local = datetime(2026, 7, 20, 8, 45, tzinfo=VN_TZ)
    event_id = _insert_device_and_event(sync_session_factory, "60002", "checkin", checkin_local.astimezone(timezone.utc))

    process_device_event(str(event_id), session_factory=sync_session_factory)

    db = sync_session_factory()
    row = db.execute(text("SELECT status FROM attendance_records WHERE employee_id = :id"), {"id": emp_id}).fetchone()
    assert row.status == "late"
    db.close()


def test_unknown_device_user_id_marks_event_error_no_record(sync_session_factory):
    event_id = _insert_device_and_event(sync_session_factory, "99999-unknown", "checkin", datetime.now(timezone.utc))

    process_device_event(str(event_id), session_factory=sync_session_factory)

    db = sync_session_factory()
    event_row = db.execute(
        text("SELECT processed, error FROM device_events WHERE id = :id"), {"id": event_id}
    ).fetchone()
    assert event_row.processed is True
    assert "Unknown device_user_id" in event_row.error
    count = db.execute(text("SELECT COUNT(*) FROM attendance_records")).scalar()
    assert count == 0
    db.close()


def test_checkout_updates_existing_record_and_recalculates_status(sync_session_factory):
    emp_id, _ = _setup_employee_and_shift(
        sync_session_factory, "60003", start_time="08:30", end_time="17:30", tolerance_minutes=10
    )
    checkin_local = datetime(2026, 7, 20, 8, 20, tzinfo=VN_TZ)
    checkin_event = _insert_device_and_event(sync_session_factory, "60003", "checkin", checkin_local.astimezone(timezone.utc))
    process_device_event(str(checkin_event), session_factory=sync_session_factory)

    checkout_local = datetime(2026, 7, 20, 17, 35, tzinfo=VN_TZ)
    checkout_event = _insert_device_and_event(sync_session_factory, "60003", "checkout", checkout_local.astimezone(timezone.utc))
    process_device_event(str(checkout_event), session_factory=sync_session_factory)

    db = sync_session_factory()
    row = db.execute(
        text("SELECT status, check_in_time, check_out_time FROM attendance_records WHERE employee_id = :id"),
        {"id": emp_id},
    ).fetchone()
    assert row.check_in_time is not None
    assert row.check_out_time is not None
    assert row.status == "on_time"
    db.close()


def test_overnight_checkout_updates_previous_day_record_not_a_new_one(sync_session_factory):
    emp_id, _ = _setup_employee_and_shift(
        sync_session_factory, "60004", start_time="20:00", end_time="08:00", tolerance_minutes=15, is_overnight=True
    )
    checkin_local = datetime(2026, 7, 20, 20, 5, tzinfo=VN_TZ)
    checkin_event = _insert_device_and_event(sync_session_factory, "60004", "checkin", checkin_local.astimezone(timezone.utc))
    process_device_event(str(checkin_event), session_factory=sync_session_factory)

    checkout_local = datetime(2026, 7, 21, 7, 50, tzinfo=VN_TZ)
    checkout_event = _insert_device_and_event(sync_session_factory, "60004", "checkout", checkout_local.astimezone(timezone.utc))
    process_device_event(str(checkout_event), session_factory=sync_session_factory)

    db = sync_session_factory()
    rows = db.execute(
        text("SELECT date, check_in_time, check_out_time FROM attendance_records WHERE employee_id = :id"),
        {"id": emp_id},
    ).fetchall()
    assert len(rows) == 1
    assert rows[0].date == date(2026, 7, 20)
    assert rows[0].check_out_time is not None
    db.close()
```

- [ ] **Step 4: Run test to verify it fails**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_process_device_event.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.jobs.process_device_event'`

- [ ] **Step 5: Write `backend/app/jobs/process_device_event.py`**

```python
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db.sync_session import SyncSessionLocal
from app.models.attendance_record import AttendanceRecord
from app.models.device_event import DeviceEvent
from app.models.employee import Employee
from app.models.shift import Shift
from app.services.attendance_service import calculate_status

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def _find_record(db, employee_id, shift_id, record_date):
    return db.execute(
        select(AttendanceRecord).where(
            AttendanceRecord.employee_id == employee_id,
            AttendanceRecord.shift_id == shift_id,
            AttendanceRecord.date == record_date,
        )
    ).scalar_one_or_none()


def _apply_event_to_record(record, event) -> None:
    if event.event_type == "checkin" and record.check_in_time is None:
        record.check_in_time = event.event_time
    elif event.event_type == "checkout":
        record.check_out_time = event.event_time
    record.status = calculate_status(record.check_in_time, record.check_out_time, record.date, record._shift)
    record.updated_at = datetime.now(timezone.utc)


def process_device_event(event_id: str, session_factory=None) -> None:
    session_factory = session_factory or SyncSessionLocal
    with session_factory() as db:
        event = db.get(DeviceEvent, event_id)
        if event is None or event.processed:
            return

        employee = db.execute(
            select(Employee).where(Employee.device_user_id == event.device_user_id, Employee.is_active == True)  # noqa: E712
        ).scalar_one_or_none()

        if employee is None or employee.shift_id is None:
            event.processed = True
            event.error = f"Unknown device_user_id: {event.device_user_id}"
            event.processed_at = datetime.now(timezone.utc)
            db.commit()
            return

        shift = db.get(Shift, employee.shift_id)

        if event.event_type not in ("checkin", "checkout"):
            event.processed = True
            event.error = f"Unsupported event_type for attendance: {event.event_type}"
            event.processed_at = datetime.now(timezone.utc)
            db.commit()
            return

        event_date = event.event_time.astimezone(VN_TZ).date()
        record = _find_record(db, employee.id, shift.id, event_date)

        if record is None and event.event_type == "checkout" and shift.is_overnight:
            prev_date = event_date - timedelta(days=1)
            prev_record = _find_record(db, employee.id, shift.id, prev_date)
            if prev_record is not None:
                record = prev_record
                event_date = prev_date

        is_new = record is None
        if is_new:
            record = AttendanceRecord(
                id=uuid.uuid4(),
                employee_id=employee.id,
                shift_id=shift.id,
                date=event_date,
                type="onsite",
                status="absent",
                source_event_id=event.id,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
            db.add(record)

        record._shift = shift  # scratch attribute, not persisted — lets _apply_event_to_record reach tolerance/start_time
        _apply_event_to_record(record, event)

        event.processed = True
        event.processed_at = datetime.now(timezone.utc)

        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if not is_new:
                raise
            # Race: a concurrent worker created this (employee_id, shift_id, date) row between our
            # SELECT and INSERT. Re-fetch it and apply the event as an update instead of a duplicate insert.
            existing = _find_record(db, employee.id, shift.id, event_date)
            existing._shift = shift
            _apply_event_to_record(existing, event)
            event.processed = True
            event.processed_at = datetime.now(timezone.utc)
            db.commit()
```

Note: `record._shift` is a plain Python attribute assignment, not an ORM-mapped column — it exists only to pass the `Shift` object through to `_apply_event_to_record` without a second query, and is never written to the database (SQLAlchemy ignores attributes that aren't mapped columns/relationships when flushing).

- [ ] **Step 6: Run test to verify it passes**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_process_device_event.py -v`
Expected: 5 passed

- [ ] **Step 7: Commit**

```bash
git add backend/app/services/attendance_service.py backend/app/jobs/process_device_event.py backend/app/db/sync_session.py backend/tests/test_process_device_event.py
git commit -m "feat: add process_device_event RQ job (overnight-checkout + race-safe upsert per decisions.md)"
```

---

# Task 10: ADMS webhook — POST /iclock/cdata (ATTLOG push)

Parses the device's plain-text ATTLOG batch, stores each line as a `device_events` row, then enqueues Task 9's job. **Ordering matters: commit the `device_events` rows to the database BEFORE enqueueing jobs for them** — the RQ worker runs in a separate OS process with its own DB connection, so if a job were enqueued before the webhook's transaction commits, the worker could try to fetch an event row that isn't visible yet and silently no-op (`process_device_event` returns early when `event is None`).

**Files:**
- Modify: `backend/app/api/webhook.py` (add the POST route)
- Modify: `backend/tests/test_webhook.py`

**Interfaces:**
- Produces: route `POST /iclock/cdata` — parses `ATTLOG` body, creates `device_events` rows, enqueues `process_device_event` per row, returns `OK: <count>`

- [ ] **Step 1: Write the failing tests — append to `backend/tests/test_webhook.py`**

```python
@pytest.mark.asyncio
async def test_attlog_push_creates_device_events(client, db_session):
    device_id = await _insert_device(db_session, serial="ATTLOG001")

    body = "ATTLOG\n12345\t2026-07-20 08:22:05\t0\t15\t0\t0\n12346\t2026-07-20 08:23:11\t0\t1\t0\t0\n"
    response = await client.post(
        "/iclock/cdata", params={"SN": "ATTLOG001", "table": "ATTLOG", "Stamp": 0}, content=body.encode()
    )

    assert response.status_code == 200
    assert response.text.strip() == "OK: 2"

    result = await db_session.execute(text("SELECT COUNT(*) FROM device_events WHERE device_id = :id"), {"id": device_id})
    assert result.scalar_one() == 2


@pytest.mark.asyncio
async def test_attlog_push_maps_status_and_verify_correctly(client, db_session):
    await _insert_device(db_session, serial="ATTLOG002")

    body = "ATTLOG\n55001\t2026-07-20 08:22:05\t0\t15\t0\t0\n55001\t2026-07-20 17:30:00\t1\t1\t0\t0\n"
    await client.post("/iclock/cdata", params={"SN": "ATTLOG002"}, content=body.encode())

    result = await db_session.execute(
        text("SELECT event_type, verify_mode FROM device_events WHERE device_user_id = '55001' ORDER BY event_time")
    )
    rows = result.fetchall()
    assert rows[0].event_type == "checkin"
    assert rows[0].verify_mode == "face"
    assert rows[1].event_type == "checkout"
    assert rows[1].verify_mode == "fingerprint"


@pytest.mark.asyncio
async def test_attlog_push_unknown_device_returns_error(client, db_session):
    response = await client.post("/iclock/cdata", params={"SN": "NOTREGISTERED"}, content=b"ATTLOG\n")

    assert response.text.strip() == "ERROR"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_webhook.py -k attlog -v`
Expected: FAIL — `405 Method Not Allowed`

- [ ] **Step 3: Add the route to `backend/app/api/webhook.py`** (append; also add the new imports to the top of the file)

```python
import uuid
from fastapi import Request

from app.jobs.process_device_event import process_device_event
from app.jobs.queue import get_queue
from app.models.device_event import DeviceEvent

VERIFY_MODE_MAP = {"0": "password", "1": "fingerprint", "3": "card", "15": "face"}


@router.post("/iclock/cdata")
async def receive_attlog(
    SN: str,
    table: str = "ATTLOG",
    Stamp: int = 0,
    request: Request = None,
    db: AsyncSession = Depends(get_db),
):
    device = await _get_device_by_serial(db, SN)
    if device is None:
        return PlainTextResponse("ERROR")

    body = (await request.body()).decode("utf-8", errors="replace")
    lines = body.strip().split("\n")

    created_event_ids: list[uuid.UUID] = []
    for line in lines:
        line = line.strip()
        if not line or line.startswith("ATTLOG"):
            continue
        parts = line.split("\t")
        if len(parts) < 4:
            continue
        user_id, dt_str, status, verify = parts[0], parts[1], parts[2], parts[3]

        try:
            naive_dt = datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        event_time_utc = naive_dt.replace(tzinfo=VN_TZ).astimezone(timezone.utc)

        event = DeviceEvent(
            id=uuid.uuid4(),
            device_id=device.id,
            device_user_id=user_id,
            event_type="checkin" if status == "0" else "checkout",
            event_time=event_time_utc,
            verify_mode=VERIFY_MODE_MAP.get(verify, "unknown"),
            raw_payload={"user_id": user_id, "datetime": dt_str, "status": status, "verify": verify},
            processed=False,
            created_at=datetime.now(timezone.utc),
        )
        db.add(event)
        created_event_ids.append(event.id)

    device.last_online_at = datetime.now(timezone.utc)
    await db.commit()

    # Enqueue only AFTER commit — the RQ worker runs in a separate process with its own DB
    # connection and would not see these rows if enqueued while still inside this transaction.
    queue = get_queue()
    for event_id in created_event_ids:
        queue.enqueue(process_device_event, str(event_id))

    return PlainTextResponse(f"OK: {len(created_event_ids)}")
```

Also add `from zoneinfo import ZoneInfo` and `VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")` near the top of `backend/app/api/webhook.py` (same constant as `attendance_service.py` — duplicated here deliberately since it's a one-line stdlib constant, not worth a shared-import indirection for two files).

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_webhook.py -v`
Expected: 6 passed

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/webhook.py backend/tests/test_webhook.py
git commit -m "feat: add ADMS webhook ATTLOG push (POST /iclock/cdata)"
```

---

# Task 11: ADMS webhook — GET /iclock/getrequest (heartbeat/command dispatch) + POST /iclock/devicecmd (command result)

Completes the command-delivery loop Task 6 started: `enqueue_command`/`sync_device_time`/`sync_all_users_to_device` queue rows in `device_commands` with `status='pending'`, but nothing has delivered them to a device yet. Per `docs/HIS_ZKTeco_Fuwa_AMS_v1.0.md` §3.4-3.5: the device polls `GET /iclock/getrequest` on the interval set in Task 8's handshake response (`Delay=10` seconds); the server returns the oldest pending command as `C:<id>:<command_text>` and marks it `sent`; the device later reports the result via `POST /iclock/devicecmd`.

**Two deliberate deviations from `docs/HIS_ZKTeco_Fuwa_AMS_v1.0.md` §3.4-3.5's own reference pseudocode** (both explained inline in the code below, and to be logged in `docs/decisions.md` once this task lands):
1. The doc's snippet uses `datetime.utcnow()` (naive) for `last_online_at` — this codebase's established convention (every prior task) is `datetime.now(timezone.utc)`. Fixed to match.
2. The doc's `command_result` pseudocode updates `device_commands` by ID alone, with no check that the reporting device is the one the command was actually queued for. `device_commands.id` is a plain `SERIAL` integer (ERD §9) — trivially guessable/incrementable — so as written, any registered device could mark another device's command `done`/`error`. Added a check that `cmd.device_id == device.id` before accepting the result; a mismatch is silently ignored (returns `OK` either way, since the ADMS protocol has no error-response path here, but the command's state does not change).

**Files:**
- Modify: `backend/app/api/webhook.py` (add 2 routes)
- Modify: `backend/tests/test_webhook.py`

**Interfaces:**
- Produces: route `GET /iclock/getrequest` — plain-text; `OK` if no pending command (or the device is unknown/inactive — see note below); else marks the oldest pending `DeviceCommand` (by `created_at`) `sent` and returns `C:{id}:{command_text}`. Updates `devices.last_online_at`.
- Produces: route `POST /iclock/devicecmd` — parses the `ID=<int>&Return=<int>&CMD=...` body; updates the matching `DeviceCommand.status` to `done` (`Return=0`) or `error` (anything else) and its `result_code`; always returns `OK`.

- [ ] **Step 1: Write the failing tests — append to `backend/tests/test_webhook.py`**

```python
@pytest.mark.asyncio
async def test_getrequest_no_pending_command_returns_ok(client, db_session):
    await _insert_device(db_session, serial="HB-001")

    response = await client.get("/iclock/getrequest", params={"SN": "HB-001"})

    assert response.status_code == 200
    assert response.text.strip() == "OK"


@pytest.mark.asyncio
async def test_getrequest_returns_oldest_pending_command_and_marks_sent(client, db_session):
    device_id = await _insert_device(db_session, serial="HB-002")
    await db_session.execute(
        text(
            "INSERT INTO device_commands (device_id, command_text, status, created_at) "
            "VALUES (:did, 'DATE TIME:2026-07-20 08:00:00', 'pending', NOW() - INTERVAL '1 minute')"
        ),
        {"did": device_id},
    )
    await db_session.execute(
        text("INSERT INTO device_commands (device_id, command_text, status, created_at) VALUES (:did, 'REBOOT', 'pending', NOW())"),
        {"did": device_id},
    )
    await db_session.commit()

    response = await client.get("/iclock/getrequest", params={"SN": "HB-002"})

    assert response.status_code == 200
    body = response.text.strip()
    assert body.startswith("C:")
    assert "DATE TIME:2026-07-20 08:00:00" in body

    result = await db_session.execute(
        text("SELECT status FROM device_commands WHERE command_text = 'DATE TIME:2026-07-20 08:00:00'")
    )
    assert result.scalar_one() == "sent"


@pytest.mark.asyncio
async def test_getrequest_unknown_device_returns_ok_not_error(client, db_session):
    response = await client.get("/iclock/getrequest", params={"SN": "NOTREGISTERED"})

    assert response.status_code == 200
    assert response.text.strip() == "OK"


@pytest.mark.asyncio
async def test_devicecmd_success_marks_command_done(client, db_session):
    device_id = await _insert_device(db_session, serial="CMD-001")
    result = await db_session.execute(
        text(
            "INSERT INTO device_commands (device_id, command_text, status, created_at) "
            "VALUES (:did, 'REBOOT', 'sent', NOW()) RETURNING id"
        ),
        {"did": device_id},
    )
    cmd_id = result.scalar_one()
    await db_session.commit()

    response = await client.post(
        "/iclock/devicecmd", params={"SN": "CMD-001"}, content=f"ID={cmd_id}&Return=0&CMD=REBOOT".encode()
    )

    assert response.text.strip() == "OK"
    row = await db_session.execute(
        text("SELECT status, result_code FROM device_commands WHERE id = :id"), {"id": cmd_id}
    )
    r = row.fetchone()
    assert r.status == "done"
    assert r.result_code == 0


@pytest.mark.asyncio
async def test_devicecmd_failure_marks_command_error(client, db_session):
    device_id = await _insert_device(db_session, serial="CMD-002")
    result = await db_session.execute(
        text(
            "INSERT INTO device_commands (device_id, command_text, status, created_at) "
            "VALUES (:did, 'REBOOT', 'sent', NOW()) RETURNING id"
        ),
        {"did": device_id},
    )
    cmd_id = result.scalar_one()
    await db_session.commit()

    response = await client.post(
        "/iclock/devicecmd", params={"SN": "CMD-002"}, content=f"ID={cmd_id}&Return=1&CMD=REBOOT".encode()
    )

    assert response.text.strip() == "OK"
    row = await db_session.execute(text("SELECT status FROM device_commands WHERE id = :id"), {"id": cmd_id})
    assert row.scalar_one() == "error"


@pytest.mark.asyncio
async def test_devicecmd_rejects_command_belonging_to_another_device(client, db_session):
    device_a = await _insert_device(db_session, serial="CMD-A", token="tokA")
    device_b = await _insert_device(db_session, serial="CMD-B", token="tokB")
    result = await db_session.execute(
        text(
            "INSERT INTO device_commands (device_id, command_text, status, created_at) "
            "VALUES (:did, 'REBOOT', 'sent', NOW()) RETURNING id"
        ),
        {"did": device_a},
    )
    cmd_id = result.scalar_one()
    await db_session.commit()

    # Device B tries to report a result for Device A's command -- must not be accepted.
    response = await client.post(
        "/iclock/devicecmd", params={"SN": "CMD-B"}, content=f"ID={cmd_id}&Return=0&CMD=REBOOT".encode()
    )

    assert response.text.strip() == "OK"  # protocol has no error path here, but state must not change
    row = await db_session.execute(text("SELECT status FROM device_commands WHERE id = :id"), {"id": cmd_id})
    assert row.scalar_one() == "sent"  # unchanged
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_webhook.py -k "getrequest or devicecmd" -v`
Expected: FAIL — `404 Not Found` / `405 Method Not Allowed`

- [ ] **Step 3: Add the routes to `backend/app/api/webhook.py`** (append; add `from app.models.device_command import DeviceCommand` to the top)

```python
from app.models.device_command import DeviceCommand


@router.get("/iclock/getrequest")
async def heartbeat(SN: str, db: AsyncSession = Depends(get_db)):
    device = await _get_device_by_serial(db, SN)
    if device is None:
        # Per docs/HIS_ZKTeco_Fuwa_AMS_v1.0.md §3.4: unlike /iclock/cdata's handshake (which
        # 401s an unknown serial), an unrecognized heartbeat just gets "OK" -- there is no
        # config/auth handed out here for an attacker to learn from, and a device that was
        # deactivated after registering should quietly stop receiving commands, not get an
        # error response it has no handler for.
        return PlainTextResponse("OK")

    device.last_online_at = datetime.now(timezone.utc)

    pending_cmd = (
        await db.execute(
            select(DeviceCommand)
            .where(DeviceCommand.device_id == device.id, DeviceCommand.status == "pending")
            .order_by(DeviceCommand.created_at)
            .limit(1)
        )
    ).scalar_one_or_none()

    if pending_cmd is None:
        await db.commit()
        return PlainTextResponse("OK")

    pending_cmd.status = "sent"
    pending_cmd.sent_at = datetime.now(timezone.utc)
    await db.commit()

    return PlainTextResponse(f"C:{pending_cmd.id}:{pending_cmd.command_text}")


@router.post("/iclock/devicecmd")
async def command_result(SN: str, request: Request, db: AsyncSession = Depends(get_db)):
    device = await _get_device_by_serial(db, SN)
    body = (await request.body()).decode("utf-8", errors="replace")
    params = dict(p.split("=", 1) for p in body.split("&") if "=" in p)

    if device is not None:
        try:
            cmd_id = int(params.get("ID", -1))
            return_code = int(params.get("Return", -1))
        except ValueError:
            return PlainTextResponse("OK")

        cmd = await db.get(DeviceCommand, cmd_id)
        # A command can only be completed by the device it was actually queued for -- otherwise
        # any registered device could mark another device's commands done/error by guessing the
        # small sequential integer ID (device_commands.id is a plain SERIAL, per the ERD).
        if cmd is not None and cmd.device_id == device.id:
            cmd.status = "done" if return_code == 0 else "error"
            cmd.result_code = return_code
            cmd.completed_at = datetime.now(timezone.utc)
            await db.commit()

    return PlainTextResponse("OK")
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_webhook.py -v`
Expected: 12 passed (6 existing + 6 new)

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/webhook.py backend/tests/test_webhook.py
git commit -m "feat: add ADMS webhook getrequest/devicecmd (command dispatch + result reporting)"
```

---

# Task 12: End-to-end smoke test — real RQ worker process, full ATTLOG-to-attendance pipeline

Every prior task's tests either exercise `process_device_event` directly via an injectable `session_factory` (Task 9 — fast, isolated, but never runs through an actual `rq worker` process), or exercise the webhook's enqueue call without anything ever consuming the job (Task 10 — `queue.enqueue(...)` succeeds, but no worker is running during the test, so the job just sits in Redis). This task closes that gap: push a real ATTLOG batch through the real webhook, run a real `rq worker` process against it, and confirm an `attendance_records` row comes out the other end — plus that `GET /api/devices/{id}/events` (Task 7) shows the event as `processed` afterward.

**Why this needs a different test fixture than every other test in this suite:** `conftest.py`'s standard `db_session`/`client` fixtures wrap each test in an outer transaction that is **rolled back**, never truly committed — SAVEPOINTs give same-connection isolation, but nothing is ever durably written to Postgres. A real `rq worker` subprocess opens its own fresh connection; it would see none of that data. This task adds a second, narrowly-scoped fixture pair (`real_commit_session`/`real_commit_client`) that commits for real against `fuwa_db_test`, specifically so an actual separate OS process can observe the rows. Every other test in the suite keeps using the fast rollback-based fixtures — this pattern is not a replacement for them, and should not be reused outside this one smoke test without a specific reason.

**Files:**
- Modify: `backend/tests/conftest.py` (add `real_commit_session`/`real_commit_client` fixtures)
- Test: `backend/tests/test_e2e_smoke.py`

**Interfaces:** none new in application code — this task is test-only, wiring together everything Tasks 1-11 already built.

- [ ] **Step 1: Add the real-commit fixtures to `backend/tests/conftest.py`** (append)

```python
@pytest_asyncio.fixture
async def real_commit_session():
    # Unlike db_session (savepoint + rollback, same-connection-only visibility), this session
    # commits for real against fuwa_db_test -- required so the separate `rq worker` OS process
    # this task's test spawns can see the rows. Because nothing here is rolled back, the test
    # using this fixture is responsible for deleting exactly the rows it created.
    async with TestSessionLocal() as session:
        yield session
        await session.close()


@pytest_asyncio.fixture
async def real_commit_client(real_commit_session):
    async def _get_db_override():
        yield real_commit_session

    app.dependency_overrides[get_db] = _get_db_override
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
```

- [ ] **Step 2: Write `backend/tests/test_e2e_smoke.py`**

```python
import os
import subprocess
import sys
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

from app.core.config import settings

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _run_worker_burst():
    """Runs a real `rq worker --burst` process against the TEST database and TEST-visible
    Redis queue, processing every job currently enqueued then exiting. Uses the same
    DATABASE_URL-override technique already established for Alembic in Task 2: the app's
    Settings (pydantic-settings) picks up TEST_DATABASE_URL's value via a real env var,
    which takes priority over backend/.env's DATABASE_URL."""
    env = {**os.environ, "DATABASE_URL": settings.test_database_url}
    result = subprocess.run(
        [sys.executable, "-m", "rq", "worker", "default", "--burst", "--url", settings.redis_url],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, f"rq worker --burst failed:\nstdout: {result.stdout}\nstderr: {result.stderr}"


@pytest.mark.asyncio
async def test_attlog_push_processed_by_real_worker_creates_attendance_record(
    real_commit_client, real_commit_session
):
    shift_id = uuid.uuid4()
    emp_id = uuid.uuid4()
    device_id = uuid.uuid4()
    serial = f"E2E-{uuid.uuid4().hex[:8]}"

    try:
        await real_commit_session.execute(
            text(
                "INSERT INTO shifts (id, name, start_time, end_time, tolerance_minutes) "
                "VALUES (:id, 'E2E Shift', '08:30', '17:30', 10)"
            ),
            {"id": shift_id},
        )
        await real_commit_session.execute(
            text(
                "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, device_user_id, allow_remote, is_active) "
                "VALUES (:id, 'E2E Employee', :email, 'x', 'EMPLOYEE', :shift_id, '90001', false, true)"
            ),
            {"id": emp_id, "email": f"e2e-{uuid.uuid4().hex[:8]}@test.com", "shift_id": shift_id},
        )
        await real_commit_session.execute(
            text(
                "INSERT INTO devices (id, name, serial_number, device_token, port, last_attlog_stamp, is_active) "
                "VALUES (:id, 'E2E Device', :serial, :token, 4370, 0, true)"
            ),
            {"id": device_id, "serial": serial, "token": f"tok-{uuid.uuid4().hex[:8]}"},
        )
        await real_commit_session.commit()

        # Checkin at 08:20 VN local -- before the 08:30+10min=08:40 deadline.
        checkin_local = datetime(2026, 7, 20, 8, 20, tzinfo=VN_TZ)
        dt_str = checkin_local.strftime("%Y-%m-%d %H:%M:%S")
        body = f"ATTLOG\n90001\t{dt_str}\t0\t15\t0\t0\n"

        push_response = await real_commit_client.post(
            "/iclock/cdata", params={"SN": serial}, content=body.encode()
        )
        assert push_response.text.strip() == "OK: 1"

        # Job is enqueued but nothing is consuming the queue yet -- run a real worker process,
        # burst mode, against the same Redis queue and the TEST database.
        _run_worker_burst()

        # The worker committed via its own, completely separate connection/process -- this
        # query is a fresh read under READ COMMITTED, so it sees the worker's commit.
        row = (
            await real_commit_session.execute(
                text(
                    "SELECT status, check_in_time, check_out_time FROM attendance_records WHERE employee_id = :id"
                ),
                {"id": emp_id},
            )
        ).fetchone()
        assert row is not None
        assert row.check_in_time is not None
        # Only a checkin was pushed -- per Task 9's calculate_status, status stays "incomplete"
        # until a checkout is also processed (see docs/fuwa_ams_erd.sql's status column comment
        # and the 2026-07-20 [backend, jobs] decisions.md entry).
        assert row.status == "incomplete"

        event_row = (
            await real_commit_session.execute(
                text("SELECT processed FROM device_events WHERE device_user_id = '90001'")
            )
        ).fetchone()
        assert event_row.processed is True

        # Task 7's event-log endpoint should now show this event as processed.
        events_response = await real_commit_client.get(
            f"/api/devices/{device_id}/events",
            headers={"Authorization": f"Bearer {await _get_director_token(real_commit_client, real_commit_session)}"},
        )
        events = events_response.json()["data"]
        assert any(e["device_user_id"] == "90001" and e["processed"] is True for e in events)

    finally:
        # No outer transaction to roll back here -- delete exactly what this test created.
        await real_commit_session.execute(text("DELETE FROM attendance_records WHERE employee_id = :id"), {"id": emp_id})
        await real_commit_session.execute(text("DELETE FROM device_events WHERE device_user_id = '90001'"))
        await real_commit_session.execute(text("DELETE FROM devices WHERE id = :id"), {"id": device_id})
        await real_commit_session.execute(text("DELETE FROM employees WHERE id = :id"), {"id": emp_id})
        await real_commit_session.execute(text("DELETE FROM shifts WHERE id = :id"), {"id": shift_id})
        await real_commit_session.commit()


async def _get_director_token(client, session):
    from app.core.security import hash_password

    emp_id = str(uuid.uuid4())
    email = f"e2e-director-{uuid.uuid4().hex[:8]}@company.com"
    await session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, allow_remote, is_active) "
            "VALUES (:id, 'E2E Director', :email, :hash, 'DIRECTOR', false, true)"
        ),
        {"id": emp_id, "email": email, "hash": hash_password("Secret@123")},
    )
    await session.commit()
    resp = await client.post("/api/auth/login", json={"email": email, "password": "Secret@123"})
    token = resp.json()["data"]["access_token"]
    await session.execute(text("DELETE FROM employees WHERE id = :id"), {"id": emp_id})
    await session.commit()
    return token
```

Note: `_get_director_token` deletes its own throwaway DIRECTOR row immediately after login (the JWT itself remains valid for the rest of the test — auth is checked against the token's signature/claims, not a live DB row, per M1's JWT design) so it doesn't leak into the `finally` block's cleanup accounting above.

- [ ] **Step 3: Run test to verify it fails**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_e2e_smoke.py -v`
Expected: FAIL — `real_commit_session`/`real_commit_client` fixtures not found (Step 1 not yet applied) or, once Step 1 is applied, FAIL on the worker/attendance assertions until the rest of the stack (Tasks 1-11) is wired correctly (it already is, by this point in the plan — this is confirming the wiring, not adding new production code)

- [ ] **Step 4: Ensure prerequisites, then run test to verify it passes**

Run:
```
docker compose up -d redis    # from repo root, if not already running
cd backend && .venv312/Scripts/python.exe -m pytest tests/test_e2e_smoke.py -v
```
Expected: 1 passed. This test is slower than the rest of the suite (spawns a real subprocess) — that's expected for an end-to-end smoke test.

- [ ] **Step 5: Run the full suite once more to confirm no regressions**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/ -v`
Expected: all tests pass, including the new smoke test

- [ ] **Step 6: Commit**

```bash
git add backend/tests/conftest.py backend/tests/test_e2e_smoke.py
git commit -m "test: add end-to-end smoke test (real RQ worker, ATTLOG push to attendance_records)"
```

**M2 MILESTONE COMPLETE** once Task 12 passes: hardware integration layer (device management API, ADMS push-protocol webhook, background attendance-finalization job) is fully implemented and tested end-to-end.
