"""The scheduled tasks. A crawl with no crawler yet records its run as SKIPPED, never as a
success, and the jobs of later FRs only write a log line. The main runs read the portals (FR-009,
FR-011): here they are replaced, as no test opens a portal."""

from __future__ import annotations

import dataclasses

import pytest
from celery.signals import setup_logging
from django.conf import settings
from django.test import override_settings

from tenderscout.db.models import CrawlRun
from tenderscout.portals.egp import adapter as egp
from tenderscout.portals.ppip import adapter as ppip
from tenderscout.scheduling.locks import PortalLock
from tenderscout.scheduling.runs import PortalRun
from tenderscout.tasks import crawl, notify, process

pytestmark = [
    pytest.mark.fr("FR-007"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("redis_client"),
]


@pytest.fixture(autouse=True)
def no_portal_is_opened(monkeypatch: pytest.MonkeyPatch) -> None:
    def read_nothing(run: PortalRun) -> bool:
        return True

    monkeypatch.setattr(ppip, "read_active", read_nothing)
    monkeypatch.setattr(egp, "read_active", read_nothing)


def _runs() -> list[tuple[str | None, str | None, str | None]]:
    rows = CrawlRun.objects.order_by("id")
    return [(r.portal, r.mode, r.status) for r in rows]


def test_the_main_run_takes_ppip_first_then_egp() -> None:
    crawl.main_run.apply(throw=True)
    assert _runs() == [("PPIP", "MAIN", "SUCCEEDED"), ("EGP", "MAIN", "SUCCEEDED")]


def test_a_portal_with_its_own_time_is_read_alone() -> None:
    crawl.main_run.apply(args=("PPIP",), throw=True)
    crawl.main_run.apply(args=("EGP",), throw=True)
    assert _runs() == [("PPIP", "MAIN", "SUCCEEDED"), ("EGP", "MAIN", "SUCCEEDED")]


def test_history_and_midday_record_their_mode() -> None:
    crawl.history.apply(throw=True)
    crawl.midday_check.apply(throw=True)
    assert [mode for _, mode, _ in _runs()] == ["HISTORY"] * 2 + ["MIDDAY"] * 2
    for row in CrawlRun.objects.all():
        assert (row.status, row.finished_at is not None) == ("SKIPPED", True)
        assert "not built" in (row.notes or "")


def test_the_switched_off_egp_adapter_is_not_run() -> None:
    env = settings.TENDERSCOUT_ENV
    off = dataclasses.replace(env.crawl, egp_enabled=False)
    with override_settings(TENDERSCOUT_ENV=dataclasses.replace(env, crawl=off)):
        crawl.main_run.apply(throw=True)
        crawl.main_run.apply(args=("EGP",), throw=True)
    assert _runs() == [("PPIP", "MAIN", "SUCCEEDED")]


def test_a_busy_portal_is_left_alone_and_the_other_still_runs() -> None:
    PortalLock("PPIP").acquire()
    crawl.main_run.apply(throw=True)
    assert _runs() == [("EGP", "MAIN", "SUCCEEDED")]


def test_a_failure_on_one_portal_does_not_stop_the_other(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken_ppip(run: PortalRun) -> None:
        if run.row.portal == "PPIP":
            raise RuntimeError("portal down")

    monkeypatch.setattr(crawl, "_crawl", broken_ppip)
    crawl.main_run.apply(throw=True)
    assert _runs() == [("PPIP", "MAIN", "FAILED"), ("EGP", "MAIN", "SUCCEEDED")]


def test_catch_up_starts_no_run_until_fr_016_decides_which_portal_needs_one() -> None:
    crawl.catch_up.apply(throw=True)
    assert _runs() == []


def test_jobs_of_later_frs_only_write_a_log_line(
    caplog: pytest.LogCaptureFixture,
) -> None:
    tasks = (process.portfolio_reindex, notify.reminders, notify.weekly_digest)
    for task in tasks:
        task.apply(throw=True)
    events = [r for r in caplog.records if r.msg == "task.not_built"]
    assert len(events) == len(tasks)
    assert _runs() == []


def test_workers_keep_our_json_logging() -> None:
    # Celery skips its own logging setup, which prints arguments, when a receiver answers.
    assert setup_logging.send(sender=None)
