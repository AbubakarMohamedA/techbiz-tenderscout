"""Go-live check A1 (§19.2): both portals read successfully on N consecutive nights in staging,
100% of the scheduled runs. Waived by the owner on 17 Dec 2026 (blueprint 3.11); kept so the
staging nights can still be measured: `manage.py staging_nights`.

A night is a calendar day in Africa/Nairobi. It is good when, for every enabled portal, the day
has at least as many SUCCEEDED main runs as its cron has times that day, and no main or catch-up
run of the portal ended FAILED, HALTED or SKIPPED.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Any, Protocol
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import Count, Q

from tenderscout.db.models import CrawlRun
from tenderscout.scheduling.portals import enabled_portals
from tenderscout.scheduling.runs import RunMode, RunStatus
from tenderscout.scheduling.schedules import crontab_of

_BAD = (RunStatus.FAILED, RunStatus.HALTED, RunStatus.SKIPPED)


class Writer(Protocol):
    def write(self, text: str, /) -> object: ...


@dataclass(frozen=True)
class Night:
    day: dt.date
    expected: dict[str, int]
    succeeded: dict[str, int]
    failed: dict[str, int]

    @property
    def good(self) -> bool:
        return all(
            want > 0 and self.succeeded[portal] >= want and not self.failed[portal]
            for portal, want in self.expected.items()
        )


@dataclass(frozen=True)
class Report:
    nights: list[Night]  # oldest first
    count: int

    @property
    def streak(self) -> int:
        """Good nights in a row, counted back from the last one."""
        streak = 0
        for night in reversed(self.nights):
            if not night.good:
                break
            streak += 1
        return streak

    @property
    def passed(self) -> bool:
        return self.streak >= self.count


def _zone() -> ZoneInfo:
    return ZoneInfo(settings.TIME_ZONE)


def times_on(cron: str, day: dt.date) -> int:
    """How many times the cron expression fires on `day`."""
    entry: Any = crontab_of(cron)  # celery-types does not know its fields
    if day.month not in entry.month_of_year or day.day not in entry.day_of_month:
        return 0
    if day.isoweekday() % 7 not in entry.day_of_week:
        return 0
    return len(entry.hour) * len(entry.minute)


def _night(day: dt.date, crons: dict[str, str]) -> Night:
    start = dt.datetime.combine(day, dt.time(), _zone())
    runs = CrawlRun.objects.filter(
        portal__in=list(crons),
        started_at__gte=start,
        started_at__lt=start + dt.timedelta(days=1),
    )
    counted = {
        row["portal"]: row
        for row in runs.values("portal").annotate(
            ok=Count("id", filter=Q(mode=RunMode.MAIN, status=RunStatus.SUCCEEDED)),
            bad=Count(
                "id",
                filter=Q(mode__in=[RunMode.MAIN, RunMode.CATCH_UP], status__in=_BAD),
            ),
        )
    }
    empty = {"ok": 0, "bad": 0}
    return Night(
        day=day,
        expected={portal: times_on(cron, day) for portal, cron in crons.items()},
        succeeded={portal: counted.get(portal, empty)["ok"] for portal in crons},
        failed={portal: counted.get(portal, empty)["bad"] for portal in crons},
    )


def check(until: dt.date, crons: dict[str, str], count: int = 5) -> Report:
    """The `count` nights that end with `until`."""
    days = [until - dt.timedelta(days=back) for back in range(count - 1, -1, -1)]
    return Report(nights=[_night(day, crons) for day in days], count=count)


def scheduled_crons() -> dict[str, str]:
    """The main-run times of the enabled portals (ADR 0051): e-GP has its own unless it is read
    in the main run."""
    pipeline = settings.TENDERSCOUT_ENV.pipeline
    times = {
        "PPIP": pipeline.main_run_cron,
        "EGP": pipeline.egp_run_cron or pipeline.main_run_cron,
    }
    return {portal: times[portal] for portal in enabled_portals()}


def main(until: dt.date, crons: dict[str, str], count: int, out: Writer) -> int:
    report = check(until, crons, count)
    for night in report.nights:
        parts = ", ".join(
            f"{p} {night.succeeded[p]}/{night.expected[p]} ok, {night.failed[p]} failed"
            for p in crons
        )
        out.write(
            f"{night.day.isoformat()}  {'good' if night.good else 'BAD '}  {parts}\n"
        )
    good = sum(night.good for night in report.nights)
    out.write(
        f"{good} of {count} nights good; {report.streak} in a row up to {until}.\n"
    )
    return 0 if report.passed else 1
