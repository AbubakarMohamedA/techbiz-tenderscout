"""The daily schedule (§8.1) as Celery Beat entries.

Times are cron expressions from config/settings.yaml and MAIN_RUN_CRON, already checked at
start-up (common.cron), in the time zone of the settings: Africa/Nairobi.
"""

from __future__ import annotations

from typing import Any

from celery.schedules import crontab

from common.app_config_models import Schedule

# A job still waiting in the queue after this long is dropped: after an outage the worker must
# not run every missed night at once. Long enough for a catch-up to wait for a slow main run.
EXPIRES_S = 4 * 60 * 60
# PPIP may be read every hour (ADR 0051): a run that could not start within the hour is replaced by
# the next one, or the two would follow each other at once.
PPIP_EXPIRES_S = 55 * 60

# Not a time of §8.1: a look at the Claude queue every minute, which is what makes work go on by
# itself after a limit (§5.4.1). A look that waited a minute is dropped: the next one is there.
LLM_QUEUE: dict[str, Any] = {
    "task": "llm.run_queue",
    "schedule": crontab(),
    "options": {"expires": 60},
}

# The board goes out when the last tender of the night was told (§14.7). Nothing tells when that is,
# so this job looks, and sends it once a night (ADR 0040).
DEADLINE_BOARD: dict[str, Any] = {
    "task": "notify.deadline_board",
    "schedule": crontab(minute="*/5"),
    "options": {"expires": 5 * 60},
}

# Looks for missed runs and other silent failures, and mails the System Admin's alerts (§17.2).
MONITORING: dict[str, Any] = {
    "task": "monitoring.check",
    "schedule": crontab(minute="*/5"),
    "options": {"expires": 5 * 60},
}


def _values(field: str, low: int, high: int) -> str | list[int]:
    """The numbers a cron field stands for; `*` stays as it is."""
    if field == "*":
        return field
    values: set[int] = set()
    for part in field.split(","):
        span, _, step = part.partition("/")
        first, _, last = span.partition("-")
        if first == "*":
            first, last = str(low), str(high)
        elif not last:
            last = str(high) if step else first  # "5/20" is from 5 on, every 20
        values.update(range(int(first), int(last) + 1, int(step or 1)))
    return sorted(values)


def crontab_of(expression: str) -> crontab:
    """Every form common.cron accepts, also those Celery would refuse: 7 for Sunday, `5/20`."""
    minute, hour, day, month, weekday = expression.split()
    weekdays = _values(weekday, 0, 6)
    if isinstance(weekdays, list):
        weekdays = sorted({number % 7 for number in weekdays})
    return crontab(
        minute=_values(minute, 0, 59),
        hour=_values(hour, 0, 23),
        day_of_month=_values(day, 1, 31),
        month_of_year=_values(month, 1, 12),
        day_of_week=weekdays,
    )


def beat_schedule(
    main_run_cron: str,
    schedule: Schedule,
    egp_run_cron: str = "",
    *,
    backup_cron: str = "",
) -> dict[str, dict[str, Any]]:
    """The CELERY_BEAT_SCHEDULE setting: one entry per job and time of §8.1. With `egp_run_cron`
    the main run reads PPIP only, and e-GP has its own times (ADR 0051). With `backup_cron` the
    database is backed up every night (§16, ADR 0053)."""
    jobs = [
        ("portfolio-reindex", "process.portfolio_reindex", schedule.portfolio_reindex),
        ("main-run", "crawl.main_run", main_run_cron),
        ("history", "crawl.history", schedule.history),
        ("reminders", "notify.reminders", schedule.reminders),
        ("weekly-digest", "notify.weekly_digest", schedule.weekly_digest),
        ("catalogue", "catalogue.refresh", schedule.catalogue_refresh),
    ]
    jobs += [
        (f"catch-up-{number}", "crawl.catch_up", cron)
        for number, cron in enumerate(schedule.catch_up, start=1)
    ]
    if schedule.midday_check.enabled:
        jobs.append(("midday-check", "crawl.midday_check", schedule.midday_check.cron))
    if backup_cron:
        jobs.append(("backup", "ops.backup", backup_cron))
    entries = {
        name: {
            "task": task,
            "schedule": crontab_of(cron),
            "options": {"expires": EXPIRES_S},
        }
        for name, task, cron in jobs
    }
    if egp_run_cron:
        main = entries["main-run"]
        entries["egp-run"] = main | {
            "schedule": crontab_of(egp_run_cron),
            "args": ("EGP",),
        }
        entries["main-run"] = main | {
            "args": ("PPIP",),
            "options": {"expires": PPIP_EXPIRES_S},
        }
    return entries | {
        "llm-queue": LLM_QUEUE,
        "deadline-board": DEADLINE_BOARD,
        "monitoring": MONITORING,
    }
