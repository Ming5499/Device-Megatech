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
    # Security: password_hash must never leave the employees table via outbox
    assert "password_hash" not in event["payload"]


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
    # Security: password_hash must never leave the employees table via outbox
    assert "password_hash" not in event["payload"]


@pytest.mark.asyncio
async def test_insert_employee_emits_event_with_exact_denylist_payload_keys(db_session):
    # The trigger strips password_hash via a DENYLIST ("- 'password_hash'"), not an
    # allowlist. That means any future column added to employees is exported to the
    # Hub automatically and silently unless something forces a conscious decision.
    # This test pins the exact key set (employees columns minus password_hash, per
    # app/models/employee.py) so adding a column fails this test until someone
    # deliberately updates it -- a regression guard, not a change to the trigger itself.
    emp_id = await _insert_employee(db_session)
    event = await _latest_event(db_session, "employee", emp_id)
    assert set(event["payload"].keys()) == {
        "id",
        "department_id",
        "office_id",
        "shift_id",
        "full_name",
        "email",
        "role",
        "job_title",
        "employee_code",
        "device_user_id",
        "phone",
        "allow_remote",
        "photo_url",
        "is_active",
        "last_login_at",
        "created_at",
        "updated_at",
        "attention_note",
        "attention_note_acknowledged_at",
        "fingerprint_enrolled_at",
        "face_enrolled_at",
    }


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
