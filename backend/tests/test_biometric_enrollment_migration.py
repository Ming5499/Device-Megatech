import pytest
from sqlalchemy import text


@pytest.mark.asyncio
async def test_employees_table_has_biometric_enrollment_columns(db_session):
    result = await db_session.execute(
        text("SELECT column_name, is_nullable FROM information_schema.columns WHERE table_name = 'employees' "
             "AND column_name IN ('fingerprint_enrolled_at', 'face_enrolled_at')")
    )
    rows = {row[0]: row[1] for row in result.all()}
    assert rows == {"fingerprint_enrolled_at": "YES", "face_enrolled_at": "YES"}
