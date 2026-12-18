"""Go-live check A1: both portals read successfully on five consecutive nights in staging, 100% of
the scheduled runs (§19.2). The owner waived A1 on 17 Dec 2026 (blueprint 3.11); the check is still
there for whoever wants to measure the staging nights: `manage.py staging_nights`."""

from __future__ import annotations

import datetime as dt
from io import StringIO
from zoneinfo import ZoneInfo

import pytest
from django.core.management import call_command

from tenderscout.db.models import CrawlRun
from tenderscout.ops import nights
from tenderscout.ops.nights import Night

pytestmark = [pytest.mark.fr("FR-049"), pytest.mark.django_db]

NAIROBI = ZoneInfo("Africa/Nairobi")
CRONS = {"PPIP": "0 * * * *", "EGP": "0 0,8,12,16 * * *"}
LAST = dt.date(2026, 12, 25)


def _runs(
    day: dt.date, portal: str, hours: list[int], status: str = "SUCCEEDED"
) -> None:
    for hour in hours:
        start = dt.datetime.combine(day, dt.time(hour, 0, 30), NAIROBI)
        CrawlRun.objects.create(
            portal=portal,
            mode="MAIN",
            status=status,
            started_at=start,
            finished_at=start + dt.timedelta(minutes=5),
        )


def _good_night(day: dt.date) -> None:
    _runs(day, "PPIP", list(range(24)))
    _runs(day, "EGP", [0, 8, 12, 16])


def test_five_consecutive_staging_nights_succeed() -> None:
    """A1: every scheduled run of both portals succeeded on each of the last five nights."""
    for back in range(5):
        _good_night(LAST - dt.timedelta(days=back))

    report = nights.check(LAST, CRONS, count=5)

    assert report.passed
    assert report.streak == 5
    assert [n.day for n in report.nights] == [
        LAST - dt.timedelta(days=b) for b in range(4, -1, -1)
    ]
    assert all(n.good for n in report.nights)
    first = report.nights[0]
    assert first.expected == {"PPIP": 24, "EGP": 4}
    assert first.succeeded == {"PPIP": 24, "EGP": 4}


def test_one_failed_run_breaks_the_streak() -> None:
    for back in range(5):
        _good_night(LAST - dt.timedelta(days=back))
    _runs(LAST - dt.timedelta(days=1), "EGP", [12], status="HALTED")

    report = nights.check(LAST, CRONS, count=5)

    assert not report.passed
    assert report.streak == 1  # only the last night counts after the bad one
    bad = report.nights[-2]
    assert not bad.good
    assert bad.failed == {"PPIP": 0, "EGP": 1}


def test_a_missing_run_is_not_a_success() -> None:
    """100% of scheduled runs: an hour without a run spoils the night."""
    for back in range(5):
        day = LAST - dt.timedelta(days=back)
        _runs(day, "EGP", [0, 8, 12, 16])
        _runs(day, "PPIP", [h for h in range(24) if back != 2 or h != 13])

    report = nights.check(LAST, CRONS, count=5)

    assert not report.passed
    assert report.nights[2].succeeded["PPIP"] == 23
    assert not report.nights[2].good


def test_only_the_enabled_portals_are_checked_by_the_command(settings: object) -> None:
    for back in range(5):
        _runs(LAST - dt.timedelta(days=back), "PPIP", list(range(24)))
    out = StringIO()
    crons = {"PPIP": "0 * * * *"}

    code = nights.main(LAST, crons, count=5, out=out)

    assert code == 0
    assert "5 of 5 nights good" in out.getvalue()


def test_the_command_fails_while_nights_are_missing() -> None:
    out = StringIO()
    with pytest.raises(SystemExit) as stopped:
        call_command("staging_nights", "--until", LAST.isoformat(), stdout=out)
    assert stopped.value.code == 1
    assert "0 of 5 nights good" in out.getvalue()


def test_the_command_reads_the_portal_times_of_the_settings() -> None:
    crons = nights.scheduled_crons()
    assert crons["PPIP"]
    assert set(crons) <= {"PPIP", "EGP"}


def test_a_night_without_scheduled_runs_is_not_good() -> None:
    night = Night(
        day=LAST, expected={"PPIP": 0}, succeeded={"PPIP": 0}, failed={"PPIP": 0}
    )
    assert not night.good
