import redis
from freezegun import freeze_time
from rq_scheduler import Scheduler
from rq_scheduler.utils import get_next_scheduled_time

from app.core.config import settings
from app.jobs.scheduler_registration import FINALIZE_CRON_UTC, register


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


def test_finalize_cron_resolves_to_16_59_utc_under_a_utc_process_clock():
    # Regression guard for a real gap found in review: Scheduler.cron() with
    # use_local_timezone=False computes the next fire time from datetime.now() (the
    # process/container's local wall clock), NOT datetime.utcnow() -- FINALIZE_CRON_UTC
    # only fires at the correct 23:59-VN instant because the container's TZ is pinned to
    # UTC (backend/Dockerfile). This test locks in that, GIVEN a UTC process clock (which
    # the Dockerfile now guarantees), the cron string's arithmetic itself resolves to the
    # intended 16:59 UTC -- it does not (and cannot, from a Python unit test) verify that
    # the real deployed container's TZ actually stays UTC; that's an infra assumption this
    # test can't reach into. If FINALIZE_CRON_UTC is ever changed by mistake (e.g. someone
    # writes "59 23" thinking it's already VN-local), this test fails.
    with freeze_time("2026-07-23 10:00:00"):  # frozen instant, UTC (freezegun's default, no tz_offset)
        next_time = get_next_scheduled_time(FINALIZE_CRON_UTC, use_local_timezone=False)
    assert next_time.hour == 16
    assert next_time.minute == 59
