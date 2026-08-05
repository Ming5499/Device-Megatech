import redis
from rq_scheduler import Scheduler

from app.core.config import settings
from app.jobs.finalize_daily_attendance import finalize_daily_attendance
from app.jobs.purge_integration_events import purge_integration_events

# 23:59 Asia/Ho_Chi_Minh = 16:59 UTC. Vietnam has no DST, so this fixed offset never drifts
# (same reasoning as frontend/src/lib/time.js's VN_OFFSET_MS).
FINALIZE_CRON_UTC = "59 16 * * *"
# 00:30 Asia/Ho_Chi_Minh = 17:30 UTC (previous day) -- runs after finalize_daily_attendance
# so the two daily background jobs don't contend for the same DB connections at once.
PURGE_CRON_UTC = "30 17 * * *"

_FINALIZE_FUNC_NAME = "app.jobs.finalize_daily_attendance.finalize_daily_attendance"
_PURGE_FUNC_NAME = "app.jobs.purge_integration_events.purge_integration_events"


def get_scheduler() -> Scheduler:
    return Scheduler(connection=redis.from_url(settings.redis_url))


def register(scheduler: Scheduler | None = None) -> None:
    scheduler = scheduler or get_scheduler()
    # Idempotent: cancel any previously-registered instance of these exact jobs before
    # re-registering, so restarting the scheduler container doesn't accumulate duplicates.
    for job in scheduler.get_jobs():
        if job.func_name in (_FINALIZE_FUNC_NAME, _PURGE_FUNC_NAME):
            scheduler.cancel(job)
    scheduler.cron(FINALIZE_CRON_UTC, func=finalize_daily_attendance, repeat=None, timeout=600)
    scheduler.cron(PURGE_CRON_UTC, func=purge_integration_events, repeat=None, timeout=600)


if __name__ == "__main__":
    register()
    print("finalize_daily_attendance registered: 23:59 Asia/Ho_Chi_Minh (cron 59 16 * * * UTC)")
    print("purge_integration_events registered: 00:30 Asia/Ho_Chi_Minh (cron 30 17 * * * UTC)")
