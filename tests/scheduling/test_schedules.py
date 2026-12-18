"""The daily schedule (§8.1): every job starts at the right UTC time for Africa/Nairobi, and the
cron forms our settings accept mean the same to Celery Beat."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from celery.schedules import crontab
from django.conf import settings

from common.env import read_env_file
from config.celery import app
from tenderscout.scheduling.schedules import beat_schedule, crontab_of

pytestmark = pytest.mark.fr("FR-007")

ENVIRONMENTS = Path(__file__).resolve().parents[2] / "config" / "environments"
# Thursday 31 December 2026, 15:00 in Nairobi: the afternoon before go-live.
AFTERNOON = datetime(2026, 12, 31, 12, 0, tzinfo=UTC)


def _next_utc(schedule: crontab, after: datetime) -> datetime:
    last, delta, _ = schedule.remaining_delta(after)
    due: datetime = last + delta
    return due.astimezone(UTC)


def _schedule(*, midday: bool = False) -> dict[str, dict[str, Any]]:
    configured = settings.TENDERSCOUT_CONFIG.settings.schedule
    check = configured.midday_check.model_copy(update={"enabled": midday})
    return beat_schedule(
        "0 0 * * *",
        configured.model_copy(update={"midday_check": check}),
        backup_cron=settings.TENDERSCOUT_CONFIG.settings.backup.cron,  # FR-049
    )


@pytest.mark.parametrize(
    ("job", "utc"),
    [
        ("portfolio-reindex", datetime(2026, 12, 31, 20, 30, tzinfo=UTC)),  # 23:30
        ("main-run", datetime(2026, 12, 31, 21, 0, tzinfo=UTC)),  # 00:00 on 1 January
        ("catch-up-1", datetime(2026, 12, 31, 23, 0, tzinfo=UTC)),  # 02:00
        ("history", datetime(2027, 1, 1, 0, 30, tzinfo=UTC)),  # 03:30
        ("catch-up-2", datetime(2027, 1, 1, 1, 0, tzinfo=UTC)),  # 04:00
        ("reminders", datetime(2027, 1, 1, 4, 0, tzinfo=UTC)),  # 07:00
        ("midday-check", datetime(2027, 1, 1, 10, 0, tzinfo=UTC)),  # 13:00
        ("weekly-digest", datetime(2027, 1, 4, 5, 0, tzinfo=UTC)),  # Monday 08:00
        ("catalogue", datetime(2027, 1, 1, 2, 0, tzinfo=UTC)),  # 05:00, monthly
    ],
)
def test_each_job_starts_at_the_right_utc_time(job: str, utc: datetime) -> None:
    schedule = _schedule(midday=True)[job]["schedule"]
    assert _next_utc(schedule, AFTERNOON) == utc


def test_the_schedule_holds_these_jobs_and_no_others() -> None:
    daily = {
        "portfolio-reindex", "main-run", "catch-up-1", "catch-up-2", "history",
        "reminders", "weekly-digest",
        "catalogue",  # monthly (FR-024)
        "llm-queue",  # every minute (FR-005)
        "deadline-board",  # every five minutes (FR-044)
        "monitoring",  # every five minutes (FR-047)
        "backup",  # every night (FR-049)
    }  # fmt: skip
    assert set(_schedule()) == daily  # the midday check is off by default
    assert set(_schedule(midday=True)) == daily | {"midday-check"}


def test_the_main_run_time_comes_from_the_environment_setting() -> None:
    configured = settings.TENDERSCOUT_CONFIG.settings.schedule
    entry = beat_schedule("15 1 * * *", configured)["main-run"]
    assert _next_utc(entry["schedule"], AFTERNOON).strftime("%H:%M") == "22:15"


def test_ppip_every_hour_and_egp_four_times_a_day() -> None:
    """The times staging and production use (ADR 0051)."""
    configured = settings.TENDERSCOUT_CONFIG.settings.schedule
    for name in ("staging", "production"):
        env = read_env_file(ENVIRONMENTS / f"{name}.env")
        entries = beat_schedule(env["MAIN_RUN_CRON"], configured, env["EGP_RUN_CRON"])
        ppip, egp = entries["main-run"], entries["egp-run"]
        assert (ppip["args"], egp["args"]) == (("PPIP",), ("EGP",))
        assert (ppip["schedule"].minute, ppip["schedule"].hour) == ({0}, set(range(24)))
        assert (egp["schedule"].minute, egp["schedule"].hour) == ({0}, {0, 8, 12, 16})
        assert ppip["options"]["expires"] < 3600


def test_celery_runs_this_schedule_in_nairobi_time() -> None:
    assert str(app.timezone) == "Africa/Nairobi"
    assert app.conf.enable_utc is True
    assert set(app.conf.beat_schedule) == set(_schedule())


def test_every_scheduled_task_exists() -> None:
    app.loader.import_default_modules()
    assert {e["task"] for e in _schedule(midday=True).values()} <= set(app.tasks)


def test_crawls_have_their_own_queue_and_late_jobs_are_dropped() -> None:
    for name, entry in _schedule(midday=True).items():
        crawls = entry["task"].startswith("crawl.")
        route = app.amqp.router.route({}, entry["task"])
        assert (route["queue"].name == "crawl") is crawls, name
        # A worker that was down for days must not run every missed night at once.
        assert 0 < entry["options"]["expires"] < 24 * 3600
    # Nor may Beat start the midnight crawl at midday because it was down at midnight.
    assert app.conf.beat_cron_starting_deadline == 3600


@pytest.mark.parametrize(
    ("expression", "field", "values"),
    [
        ("0 8 * * 7", "day_of_week", {0}),  # 7 is Sunday too; Celery only knows 0
        ("0 8 * * 5-7", "day_of_week", {5, 6, 0}),
        ("0 8 * * 0-7", "day_of_week", set(range(7))),
        ("0 8 * * *", "day_of_week", set(range(7))),
        ("*/15 * * * *", "minute", {0, 15, 30, 45}),
        ("5/20 * * * *", "minute", {5, 25, 45}),
        ("0 0-6/3,22 * * *", "hour", {0, 3, 6, 22}),
        ("0 0 */10 * *", "day_of_month", {1, 11, 21, 31}),
        ("0 0 1 1,7 *", "month_of_year", {1, 7}),
    ],
)
def test_accepted_cron_forms_mean_the_same_to_celery(
    expression: str, field: str, values: set[int]
) -> None:
    assert getattr(crontab_of(expression), field) == values
