import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError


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
    with pytest.raises(IntegrityError):
        await db_session.execute(
            sql(
                "INSERT INTO attendance_records (employee_id, shift_id, date, type) "
                "VALUES (:emp, :shift, '2026-07-20', 'manual')"
            ),
            {"emp": emp_id, "shift": shift_id},
        )
