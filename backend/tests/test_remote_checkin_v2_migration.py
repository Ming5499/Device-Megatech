import pytest
from sqlalchemy import text


@pytest.mark.asyncio
async def test_checkin_locations_table_exists(db_session):
    result = await db_session.execute(
        text("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
    )
    tables = {row[0] for row in result.fetchall()}
    assert "checkin_locations" in tables


@pytest.mark.asyncio
async def test_attendance_records_has_new_columns(db_session):
    result = await db_session.execute(
        text("SELECT column_name FROM information_schema.columns WHERE table_name='attendance_records'")
    )
    columns = {row[0] for row in result.fetchall()}
    for expected in (
        "check_out_lat", "check_out_lng", "check_out_accuracy",
        "review_status", "check_in_photo_url", "check_out_photo_url",
    ):
        assert expected in columns


@pytest.mark.asyncio
async def test_checkin_locations_approval_status_constraint(db_session):
    with pytest.raises(Exception):
        await db_session.execute(
            text(
                "INSERT INTO checkin_locations (name, latitude, longitude, approval_status) "
                "VALUES ('Bad', 16.0, 108.0, 'not_a_status')"
            )
        )
        await db_session.flush()
