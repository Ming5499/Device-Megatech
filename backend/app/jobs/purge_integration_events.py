from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from app.db.sync_session import SyncSessionLocal

RETENTION_DAYS = 90


def purge_integration_events(session_factory=None, now: datetime | None = None) -> int:
    session_factory = session_factory or SyncSessionLocal
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=RETENTION_DAYS)

    with session_factory() as db:
        result = db.execute(text("DELETE FROM integration_events WHERE occurred_at < :cutoff"), {"cutoff": cutoff})
        db.commit()
        return result.rowcount
