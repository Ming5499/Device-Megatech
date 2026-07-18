import pytest
from sqlalchemy import text


@pytest.mark.asyncio
async def test_foundation_tables_exist(db_session):
    result = await db_session.execute(
        text("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
    )
    tables = {row[0] for row in result.fetchall()}
    for expected in ("companies", "offices", "shifts", "departments", "employees", "refresh_tokens"):
        assert expected in tables


@pytest.mark.asyncio
async def test_shifts_single_default_constraint(db_session):
    from sqlalchemy import text as sql

    await db_session.execute(sql(
        "INSERT INTO shifts (name, start_time, end_time, is_default) "
        "VALUES ('Ca 1', '08:00', '17:00', true)"
    ))
    with pytest.raises(Exception):
        await db_session.execute(sql(
            "INSERT INTO shifts (name, start_time, end_time, is_default) "
            "VALUES ('Ca 2', '09:00', '18:00', true)"
        ))
        await db_session.flush()
