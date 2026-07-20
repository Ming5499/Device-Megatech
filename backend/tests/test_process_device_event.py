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
            "VALUES (:id, 'D', :serial, :token, 4370, 0, true)"
        ),
        {"id": device_id, "serial": f"SN-{uuid.uuid4().hex[:8]}", "token": f"tok-{uuid.uuid4().hex[:8]}"},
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
    # Per ERD's authoritative definition (attendance_records.status comment: "incomplete: co
    # vao chua co ra"), status stays "incomplete" until check_out_time is also set -- checking
    # in alone, even before the deadline, cannot yield "on_time" yet. This test verifies both:
    # the intermediate "incomplete" state right after checkin, and the on_time resolution once
    # checkout completes the record (see decisions.md 2026-07-20 [backend, jobs] entry).
    emp_id, _ = _setup_employee_and_shift(sync_session_factory, "60001", start_time="08:30", tolerance_minutes=10)
    checkin_local = datetime(2026, 7, 20, 8, 20, tzinfo=VN_TZ)
    checkin_event = _insert_device_and_event(sync_session_factory, "60001", "checkin", checkin_local.astimezone(timezone.utc))
    process_device_event(str(checkin_event), session_factory=sync_session_factory)

    db = sync_session_factory()
    row = db.execute(
        text("SELECT status, check_in_time FROM attendance_records WHERE employee_id = :id"), {"id": emp_id}
    ).fetchone()
    assert row.status == "incomplete"
    db.close()

    checkout_local = datetime(2026, 7, 20, 17, 30, tzinfo=VN_TZ)
    checkout_event = _insert_device_and_event(sync_session_factory, "60001", "checkout", checkout_local.astimezone(timezone.utc))
    process_device_event(str(checkout_event), session_factory=sync_session_factory)

    db = sync_session_factory()
    row = db.execute(
        text("SELECT status, check_in_time FROM attendance_records WHERE employee_id = :id"), {"id": emp_id}
    ).fetchone()
    assert row.status == "on_time"
    db.close()


def test_checkin_after_deadline_creates_late_record(sync_session_factory):
    # Same ERD-defined "incomplete until checkout" semantics as the on_time test above.
    emp_id, _ = _setup_employee_and_shift(sync_session_factory, "60002", start_time="08:30", tolerance_minutes=10)
    checkin_local = datetime(2026, 7, 20, 8, 45, tzinfo=VN_TZ)
    checkin_event = _insert_device_and_event(sync_session_factory, "60002", "checkin", checkin_local.astimezone(timezone.utc))
    process_device_event(str(checkin_event), session_factory=sync_session_factory)

    db = sync_session_factory()
    row = db.execute(text("SELECT status FROM attendance_records WHERE employee_id = :id"), {"id": emp_id}).fetchone()
    assert row.status == "incomplete"
    db.close()

    checkout_local = datetime(2026, 7, 20, 17, 30, tzinfo=VN_TZ)
    checkout_event = _insert_device_and_event(sync_session_factory, "60002", "checkout", checkout_local.astimezone(timezone.utc))
    process_device_event(str(checkout_event), session_factory=sync_session_factory)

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
