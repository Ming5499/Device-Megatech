import os
import subprocess
import sys
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from rq.timeouts import TimerDeathPenalty
from rq.worker import SimpleWorker
from sqlalchemy import text

from app.core.config import settings

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class PortableSimpleWorker(SimpleWorker):
    """rq's default `Worker` forks a child process per job (os.fork) and enforces job
    timeouts via `UnixSignalDeathPenalty` (signal.SIGALRM) -- both POSIX-only facilities
    that do not exist on Windows at all (confirmed: `os.fork` raises AttributeError;
    `signal.SIGALRM` is undefined), so `rq worker` cannot execute a single real job on this
    dev environment (Windows) with the defaults. `SimpleWorker` already exists in rq
    specifically to run the job in the worker's own process (no fork); pairing it with
    `TimerDeathPenalty` (threading.Timer-based, also shipped in rq) replaces the
    SIGALRM-based timeout with a portable one. Neither substitution changes what this test
    is verifying -- the job still runs inside a genuinely separate OS process (this
    module's subprocess), consuming from the real Redis queue and writing to the real test
    Postgres via its own connection; only rq's internal per-job double-fork isolation and
    OS-signal timeout enforcement are swapped for equivalent portable mechanisms, which
    behave identically here since this job finishes in well under any timeout."""

    death_penalty_class = TimerDeathPenalty


def _run_worker_burst():
    """Runs a real `rq worker --burst` process against the TEST database and TEST-visible
    Redis queue, processing every job currently enqueued then exiting. Uses the same
    DATABASE_URL-override technique already established for Alembic in Task 2: the app's
    Settings (pydantic-settings) picks up TEST_DATABASE_URL's value via a real env var,
    which takes priority over backend/.env's DATABASE_URL.

    Invoked as `python -m rq.cli` (not `python -m rq`, which fails on any OS -- the `rq`
    package ships no `__main__.py`; only its `rq.cli` subpackage does) with
    `--worker-class` pointed at `PortableSimpleWorker` above so the job actually runs on
    Windows."""
    env = {**os.environ, "DATABASE_URL": settings.test_database_url}
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "rq.cli",
            "worker",
            "default",
            "--burst",
            "--url",
            settings.redis_url,
            "--worker-class",
            "tests.test_e2e_smoke.PortableSimpleWorker",
        ],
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
