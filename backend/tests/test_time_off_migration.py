import pytest
from sqlalchemy import text


@pytest.mark.asyncio
async def test_all_time_off_tables_exist(db_session):
    result = await db_session.execute(
        text("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
    )
    tables = {row[0] for row in result.fetchall()}
    for expected in ("leave_types", "leave_allocations", "leave_requests", "holidays"):
        assert expected in tables


@pytest.mark.asyncio
async def test_leave_requests_status_constraint(db_session):
    await db_session.execute(
        text(
            "INSERT INTO leave_types (id, name, color, requires_allocation) "
            "VALUES (gen_random_uuid(), 'Test Type', '#000000', true)"
        )
    )
    with pytest.raises(Exception):
        await db_session.execute(
            text(
                "INSERT INTO leave_requests (employee_id, leave_type_id, date_from, date_to, days_count, status, created_by) "
                "SELECT gen_random_uuid(), id, '2026-01-01', '2026-01-01', 1, 'not_a_status', gen_random_uuid() FROM leave_types LIMIT 1"
            )
        )
        await db_session.flush()


@pytest.mark.asyncio
async def test_leave_requests_half_day_constraint(db_session):
    await db_session.execute(
        text(
            "INSERT INTO leave_types (id, name, color, requires_allocation) "
            "VALUES (gen_random_uuid(), 'Test Type 2', '#000000', true)"
        )
    )
    with pytest.raises(Exception):
        await db_session.execute(
            text(
                "INSERT INTO leave_requests (employee_id, leave_type_id, date_from, date_to, half_day, days_count, created_by) "
                "SELECT gen_random_uuid(), id, '2026-01-01', '2026-01-01', 'evening', 0.5, gen_random_uuid() FROM leave_types LIMIT 1"
            )
        )
        await db_session.flush()


@pytest.mark.asyncio
async def test_holidays_dates_constraint(db_session):
    with pytest.raises(Exception):
        await db_session.execute(
            text("INSERT INTO holidays (name, date_from, date_to) VALUES ('Bad', '2026-01-05', '2026-01-01')")
        )
        await db_session.flush()
