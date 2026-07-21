import uuid

import pytest
from sqlalchemy import text


@pytest.mark.asyncio
async def test_audit_logs_table_exists(db_session):
    result = await db_session.execute(
        text("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
    )
    tables = {row[0] for row in result.fetchall()}
    assert "audit_logs" in tables


@pytest.mark.asyncio
async def test_audit_logs_rejects_invalid_action(db_session):
    with pytest.raises(Exception):
        await db_session.execute(
            text(
                "INSERT INTO audit_logs (table_name, record_id, action) "
                "VALUES ('attendance_records', :rid, 'INVALID')"
            ),
            {"rid": str(uuid.uuid4())},
        )
        await db_session.flush()


@pytest.mark.asyncio
async def test_audit_logs_insert_action_requires_null_old_values(db_session):
    with pytest.raises(Exception):
        await db_session.execute(
            text(
                "INSERT INTO audit_logs (table_name, record_id, action, old_values) "
                "VALUES ('attendance_records', :rid, 'INSERT', '{}'::jsonb)"
            ),
            {"rid": str(uuid.uuid4())},
        )
        await db_session.flush()
