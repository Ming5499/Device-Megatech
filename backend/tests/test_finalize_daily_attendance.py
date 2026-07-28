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


def _insert_shift(factory, working_days="{1,2,3,4,5}", is_overnight=False):
    db = factory()
    shift_id = uuid.uuid4()
    db.execute(
        text(
            "INSERT INTO shifts (id, name, start_time, end_time, tolerance_minutes, working_days, is_overnight) "
            "VALUES (:id, 'T', '08:30', '17:30', 10, :wd, :overnight)"
        ),
        {"id": shift_id, "wd": working_days, "overnight": is_overnight},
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


def test_skips_overnight_shift_employee_on_the_shift_start_day(sync_session_factory):
    # working_days is Mon-Fri only (not every day) so that "yesterday" relative to the
    # run (2026-07-19, a Sunday) is NOT itself a working day — isolating this test to the
    # thing it actually verifies (the run must not touch *today*, 2026-07-20/Monday) without
    # an unrelated, legitimate backfill of the prior night's occurrence muddying the count.
    shift_id = _insert_shift(sync_session_factory, working_days="{1,2,3,4,5}", is_overnight=True)
    emp_id = _insert_employee(sync_session_factory, shift_id, "finalize5@test.com")

    finalize_daily_attendance(session_factory=sync_session_factory, today=date(2026, 7, 20))  # Monday

    db = sync_session_factory()
    count = db.execute(
        text("SELECT COUNT(*) FROM attendance_records WHERE employee_id = :id"), {"id": emp_id}
    ).scalar()
    assert count == 0
    db.close()


def test_finalizes_overnight_shift_employee_the_next_day(sync_session_factory):
    # Same Mon-Fri rationale as the previous test — keeps the first run a genuine no-op
    # (2026-07-19/Sunday is a day off) so the second run's record is the only one created.
    shift_id = _insert_shift(sync_session_factory, working_days="{1,2,3,4,5}", is_overnight=True)
    emp_id = _insert_employee(sync_session_factory, shift_id, "finalize6@test.com")

    finalize_daily_attendance(session_factory=sync_session_factory, today=date(2026, 7, 20))  # Monday: creates nothing
    finalize_daily_attendance(session_factory=sync_session_factory, today=date(2026, 7, 21))  # Tuesday: finalizes Monday

    db = sync_session_factory()
    row = db.execute(
        text("SELECT status, date FROM attendance_records WHERE employee_id = :id"), {"id": emp_id}
    ).fetchone()
    assert row.status == "absent"
    assert row.date == date(2026, 7, 20)
    db.close()


def test_overnight_shift_working_days_checked_against_start_day_not_run_day(sync_session_factory):
    # 2026-07-20 is a Monday, 2026-07-21 is a Tuesday.
    shift_id = _insert_shift(sync_session_factory, working_days="{1}", is_overnight=True)
    emp_id = _insert_employee(sync_session_factory, shift_id, "finalize7@test.com")

    finalize_daily_attendance(session_factory=sync_session_factory, today=date(2026, 7, 21))  # Tuesday run

    db = sync_session_factory()
    row = db.execute(
        text("SELECT status, date FROM attendance_records WHERE employee_id = :id"), {"id": emp_id}
    ).fetchone()
    assert row is not None
    assert row.status == "absent"
    assert row.date == date(2026, 7, 20)
    db.close()


def test_overnight_shift_leaves_existing_record_alone(sync_session_factory):
    shift_id = _insert_shift(sync_session_factory, working_days="{1,2,3,4,5,6,7}", is_overnight=True)
    emp_id = _insert_employee(sync_session_factory, shift_id, "finalize8@test.com")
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

    finalize_daily_attendance(session_factory=sync_session_factory, today=date(2026, 7, 21))

    db = sync_session_factory()
    row = db.execute(text("SELECT status FROM attendance_records WHERE id = :id"), {"id": record_id}).fetchone()
    assert row.status == "incomplete"
    count = db.execute(
        text("SELECT COUNT(*) FROM attendance_records WHERE employee_id = :id"), {"id": emp_id}
    ).scalar()
    assert count == 1
    db.close()


def test_finalize_skips_absent_record_on_holiday(sync_session_factory):
    shift_id = _insert_shift(sync_session_factory, working_days="{1,2,3,4,5,6,7}")
    emp_id = _insert_employee(sync_session_factory, shift_id, "finalize-holiday@test.com")

    today = date(2026, 9, 2)
    db = sync_session_factory()
    db.execute(
        text("INSERT INTO holidays (name, date_from, date_to) VALUES ('Quốc khánh', :d, :d)"), {"d": today}
    )
    db.commit()
    db.close()

    finalize_daily_attendance(session_factory=sync_session_factory, today=today)

    db = sync_session_factory()
    count = db.execute(
        text("SELECT COUNT(*) FROM attendance_records WHERE employee_id = :id"), {"id": emp_id}
    ).scalar()
    assert count == 0
    db.close()


def test_finalize_skips_absent_record_on_approved_leave(sync_session_factory):
    shift_id = _insert_shift(sync_session_factory, working_days="{1,2,3,4,5,6,7}")
    emp_id = _insert_employee(sync_session_factory, shift_id, "finalize-leave@test.com")

    leave_type_id = uuid.uuid4()
    today = date(2026, 8, 10)
    db = sync_session_factory()
    db.execute(
        text("INSERT INTO leave_types (id, name, color, requires_allocation) VALUES (:id, 'Nghỉ ốm', '#DC2626', false)"),
        {"id": leave_type_id},
    )
    db.execute(
        text(
            "INSERT INTO leave_requests (employee_id, leave_type_id, date_from, date_to, days_count, status, created_by) "
            "VALUES (:emp, :type, :d, :d, 1, 'approved', :emp)"
        ),
        {"emp": emp_id, "type": leave_type_id, "d": today},
    )
    db.commit()
    db.close()

    finalize_daily_attendance(session_factory=sync_session_factory, today=today)

    db = sync_session_factory()
    count = db.execute(
        text("SELECT COUNT(*) FROM attendance_records WHERE employee_id = :id"), {"id": emp_id}
    ).scalar()
    assert count == 0
    db.close()


def test_finalize_skips_absent_record_on_holiday_for_overnight_shift_yesterday(sync_session_factory):
    # Mon-Fri working days so the first run's "yesterday" (Sunday) is a legitimate day off,
    # keeping this test isolated to the thing it actually verifies: the holiday carve-out
    # applied against the overnight shift's *start* day (yesterday relative to the run that
    # finalizes it), not against the run day itself. Mirrors the Mon-Fri rationale already
    # used by test_finalizes_overnight_shift_employee_the_next_day above.
    shift_id = _insert_shift(sync_session_factory, working_days="{1,2,3,4,5}", is_overnight=True)
    emp_id = _insert_employee(sync_session_factory, shift_id, "finalize-overnight-holiday@test.com")

    shift_start_day = date(2026, 7, 20)  # Monday -- the day the overnight shift starts
    db = sync_session_factory()
    db.execute(
        text("INSERT INTO holidays (name, date_from, date_to) VALUES ('Quốc khánh', :d, :d)"), {"d": shift_start_day}
    )
    db.commit()
    db.close()

    finalize_daily_attendance(session_factory=sync_session_factory, today=date(2026, 7, 19))  # Sunday: no-op (day off)
    finalize_daily_attendance(session_factory=sync_session_factory, today=date(2026, 7, 21))  # Tuesday: finalizes Monday

    db = sync_session_factory()
    count = db.execute(
        text("SELECT COUNT(*) FROM attendance_records WHERE employee_id = :id"), {"id": emp_id}
    ).scalar()
    assert count == 0
    db.close()


def test_finalize_skips_absent_record_on_approved_leave_for_overnight_shift_yesterday(sync_session_factory):
    # Same Mon-Fri rationale as the holiday counterpart above -- isolates the test to the
    # on_leave_yesterday branch (the leave covers the overnight shift's *start* day, not the
    # run day), which the earlier same-day leave test never exercises for overnight shifts.
    shift_id = _insert_shift(sync_session_factory, working_days="{1,2,3,4,5}", is_overnight=True)
    emp_id = _insert_employee(sync_session_factory, shift_id, "finalize-overnight-leave@test.com")

    shift_start_day = date(2026, 7, 20)  # Monday -- the day the overnight shift starts
    leave_type_id = uuid.uuid4()
    db = sync_session_factory()
    db.execute(
        text("INSERT INTO leave_types (id, name, color, requires_allocation) VALUES (:id, 'Nghỉ ốm', '#DC2626', false)"),
        {"id": leave_type_id},
    )
    db.execute(
        text(
            "INSERT INTO leave_requests (employee_id, leave_type_id, date_from, date_to, days_count, status, created_by) "
            "VALUES (:emp, :type, :d, :d, 1, 'approved', :emp)"
        ),
        {"emp": emp_id, "type": leave_type_id, "d": shift_start_day},
    )
    db.commit()
    db.close()

    finalize_daily_attendance(session_factory=sync_session_factory, today=date(2026, 7, 19))  # Sunday: no-op (day off)
    finalize_daily_attendance(session_factory=sync_session_factory, today=date(2026, 7, 21))  # Tuesday: finalizes Monday

    db = sync_session_factory()
    count = db.execute(
        text("SELECT COUNT(*) FROM attendance_records WHERE employee_id = :id"), {"id": emp_id}
    ).scalar()
    assert count == 0
    db.close()
