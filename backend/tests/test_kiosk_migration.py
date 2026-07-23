import pytest
from sqlalchemy import text


@pytest.mark.asyncio
async def test_kiosk_tokens_table_exists(db_session):
    result = await db_session.execute(
        text("SELECT column_name FROM information_schema.columns WHERE table_name = 'kiosk_tokens'")
    )
    columns = {row[0] for row in result.all()}
    assert columns == {"id", "token", "device_id", "office_id", "created_by", "last_used_at", "is_active", "created_at"}


@pytest.mark.asyncio
async def test_visitor_logs_table_exists(db_session):
    result = await db_session.execute(
        text("SELECT column_name FROM information_schema.columns WHERE table_name = 'visitor_logs'")
    )
    columns = {row[0] for row in result.all()}
    assert columns == {"id", "kiosk_token_id", "device_id", "office_id", "visitor_name", "id_number", "vehicle_plate", "purpose", "created_at"}
