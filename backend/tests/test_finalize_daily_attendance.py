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
