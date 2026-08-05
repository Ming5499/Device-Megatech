import redis
from rq_scheduler import Scheduler

from app.core.config import settings
from app.jobs.scheduler_registration import FINALIZE_CRON_UTC, PURGE_CRON_UTC, register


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
    assert len(jobs) == 2
    func_names = {job.func_name for job in jobs}
    assert func_names == {
        "app.jobs.finalize_daily_attendance.finalize_daily_attendance",
        "app.jobs.purge_integration_events.purge_integration_events",
    }

    for job in jobs:
        scheduler.cancel(job)


def test_register_is_idempotent_on_repeated_calls():
    scheduler = _clean_scheduler()

    register(scheduler)
    register(scheduler)

    jobs = list(scheduler.get_jobs())
    assert len(jobs) == 2

    for job in jobs:
        scheduler.cancel(job)


def test_register_stores_the_exact_cron_string_and_utc_intent():
    # Portable regression guard for a real gap found in review: rq_scheduler's actual
    # next-fire-time computation (Scheduler.cron() -> get_next_scheduled_time()) calls
    # datetime.now().astimezone(UTC) on a NAIVE datetime, which consults the REAL host
    # OS timezone -- not something a freeze_time()-based test can portably override
    # (confirmed empirically: freezegun's tz_offset does not change this function's
    # output). That computation is only correct in production because the container's
    # TZ is pinned to UTC (backend/Dockerfile). This test instead locks in what we CAN
    # portably verify without touching OS timezone at all: the exact cron string and
    # the use_local_timezone=False intent that Scheduler.cron() stores verbatim on the
    # job's `meta` dict, regardless of host OS. Catches a fat-fingered cron string (e.g.
    # "59 23" written by someone forgetting the UTC conversion) or an accidental
    # use_local_timezone=True -- it does not and cannot verify the container's real TZ
    # config, which is an infra assumption outside what a Python unit test can reach.
    scheduler = _clean_scheduler()

    register(scheduler)

    jobs = {job.func_name: job for job in scheduler.get_jobs()}

    finalize_job = jobs["app.jobs.finalize_daily_attendance.finalize_daily_attendance"]
    assert finalize_job.meta["cron_string"] == FINALIZE_CRON_UTC
    assert finalize_job.meta["use_local_timezone"] is False

    purge_job = jobs["app.jobs.purge_integration_events.purge_integration_events"]
    assert purge_job.meta["cron_string"] == PURGE_CRON_UTC
    assert purge_job.meta["use_local_timezone"] is False

    for job in jobs.values():
        scheduler.cancel(job)
