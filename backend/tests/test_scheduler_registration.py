import redis
from rq_scheduler import Scheduler

from app.core.config import settings
from app.jobs.scheduler_registration import register


def _clean_scheduler() -> Scheduler:
    conn = redis.from_url(settings.redis_url)
    scheduler = Scheduler(connection=conn)
    for job in scheduler.get_jobs():
        scheduler.cancel(job)
    return scheduler


def test_register_schedules_exactly_one_finalize_job():
    scheduler = _clean_scheduler()

    register(scheduler)

    jobs = list(scheduler.get_jobs())
    assert len(jobs) == 1
    assert jobs[0].func_name == "app.jobs.finalize_daily_attendance.finalize_daily_attendance"

    scheduler.cancel(jobs[0])


def test_register_is_idempotent_on_repeated_calls():
    scheduler = _clean_scheduler()

    register(scheduler)
    register(scheduler)

    jobs = list(scheduler.get_jobs())
    assert len(jobs) == 1

    scheduler.cancel(jobs[0])
