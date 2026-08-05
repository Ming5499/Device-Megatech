import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app.db.sync_session import sync_test_engine


@pytest.fixture
def sync_session_factory():
    connection = sync_test_engine.connect()
    trans = connection.begin()
    factory = sessionmaker(bind=connection, join_transaction_mode="create_savepoint")
    yield factory
    trans.rollback()
    connection.close()


def _insert_event(factory, occurred_at):
    db = factory()
    result = db.execute(
        text(
            "INSERT INTO integration_events (entity_type, entity_id, action, payload, occurred_at) "
            "VALUES ('department', :eid, 'insert', '{}'::jsonb, :occurred_at) RETURNING id"
        ),
        {"eid": uuid.uuid4(), "occurred_at": occurred_at},
    )
    event_id = result.scalar_one()
    db.commit()
    db.close()
    return event_id


def test_deletes_events_older_than_90_days(sync_session_factory):
    from app.jobs.purge_integration_events import purge_integration_events

    now = datetime(2026, 8, 5, tzinfo=timezone.utc)
    old_id = _insert_event(sync_session_factory, now - timedelta(days=91))

    purge_integration_events(session_factory=sync_session_factory, now=now)

    db = sync_session_factory()
    row = db.execute(text("SELECT id FROM integration_events WHERE id = :id"), {"id": old_id}).fetchone()
    db.close()
    assert row is None


def test_keeps_events_within_90_days(sync_session_factory):
    from app.jobs.purge_integration_events import purge_integration_events

    now = datetime(2026, 8, 5, tzinfo=timezone.utc)
    recent_id = _insert_event(sync_session_factory, now - timedelta(days=10))

    purge_integration_events(session_factory=sync_session_factory, now=now)

    db = sync_session_factory()
    row = db.execute(text("SELECT id FROM integration_events WHERE id = :id"), {"id": recent_id}).fetchone()
    db.close()
    assert row is not None


def test_returns_count_of_deleted_rows(sync_session_factory):
    from app.jobs.purge_integration_events import purge_integration_events

    now = datetime(2026, 8, 5, tzinfo=timezone.utc)
    _insert_event(sync_session_factory, now - timedelta(days=100))
    _insert_event(sync_session_factory, now - timedelta(days=95))
    _insert_event(sync_session_factory, now - timedelta(days=10))

    deleted_count = purge_integration_events(session_factory=sync_session_factory, now=now)

    assert deleted_count == 2
