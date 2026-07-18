import uuid

import pytest
from sqlalchemy import text


@pytest.mark.asyncio
async def test_committed_row_is_visible_within_the_same_test(db_session):
    company_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO companies (id, name) VALUES (:id, 'Isolation Test Co')"),
        {"id": company_id},
    )
    await db_session.commit()

    result = await db_session.execute(text("SELECT name FROM companies WHERE id = :id"), {"id": company_id})
    assert result.scalar_one() == "Isolation Test Co"


@pytest.mark.asyncio
async def test_previous_tests_commit_did_not_leak_into_this_test(db_session):
    result = await db_session.execute(text("SELECT COUNT(*) FROM companies WHERE name = 'Isolation Test Co'"))
    assert result.scalar_one() == 0
