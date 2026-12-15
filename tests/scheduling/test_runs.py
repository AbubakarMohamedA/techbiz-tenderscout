"""`crawl_run` records (§6.1, §7): start, finish, status and counters, one run per portal."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from redis import Redis

from tenderscout.db.models import CrawlRun
from tenderscout.scheduling.locks import LockLost, PortalBusy
from tenderscout.scheduling.runs import RunMode, RunStatus, portal_run

pytestmark = [
    pytest.mark.fr("FR-007"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("redis_client"),
]

COUNTERS = (
    "pages_visited",
    "tenders_seen",
    "tenders_new",
    "docs_downloaded",
    "errors",
)


def test_a_run_records_start_finish_status_and_counters() -> None:
    before = datetime.now(UTC)
    with portal_run("PPIP", RunMode.MAIN) as run:
        row = CrawlRun.objects.get()
        assert (row.portal, row.mode, row.status) == ("PPIP", "MAIN", "RUNNING")
        assert before <= row.started_at <= datetime.now(UTC)
        assert row.finished_at is None
        assert [getattr(row, c) for c in COUNTERS] == [0] * 5

        run.progress(pages_visited=1, tenders_seen=20, tenders_new=3)
        run.progress(pages_visited=1, docs_downloaded=4, errors=1)
        row.refresh_from_db()  # already visible while the run is going
        assert [getattr(row, c) for c in COUNTERS] == [2, 20, 3, 4, 1]

    row = CrawlRun.objects.get()
    assert row.status == "SUCCEEDED"
    assert row.started_at <= row.finished_at <= datetime.now(UTC)
    assert [getattr(row, c) for c in COUNTERS] == [2, 20, 3, 4, 1]
    assert row.notes is None


def test_a_second_run_for_the_same_portal_is_refused_and_leaves_no_record() -> None:
    with portal_run("PPIP", RunMode.MAIN):
        with (
            pytest.raises(PortalBusy),
            portal_run("PPIP", RunMode.CATCH_UP),
        ):
            pytest.fail("the second run must not start")
        with portal_run("EGP", RunMode.MAIN):
            pass
    assert CrawlRun.objects.filter(portal="PPIP").count() == 1
    with portal_run("PPIP", RunMode.CATCH_UP):  # the first run is over
        pass


def test_an_error_ends_the_run_as_failed_without_its_message() -> None:
    with (
        pytest.raises(RuntimeError),
        portal_run("PPIP", RunMode.MAIN) as run,
    ):
        run.progress(pages_visited=2)
        raise RuntimeError("text from a web page")
    row = CrawlRun.objects.get()
    assert (row.status, row.pages_visited) == ("FAILED", 2)
    assert row.finished_at is not None
    assert row.notes == "RuntimeError"
    with portal_run("PPIP", RunMode.CATCH_UP):  # the lock was released
        pass


def test_a_run_can_end_as_halted_with_the_reason() -> None:
    with portal_run("EGP", RunMode.MAIN) as run:
        run.finish(RunStatus.HALTED, "HTTP 429")
    row = CrawlRun.objects.get()
    assert (row.status, row.notes) == ("HALTED", "HTTP 429")
    assert row.finished_at is not None


def test_a_run_cannot_finish_as_running() -> None:
    with (
        pytest.raises(ValueError, match="RUNNING"),
        portal_run("PPIP", RunMode.MAIN) as run,
    ):
        run.finish(RunStatus.RUNNING)


def test_an_unknown_counter_is_refused() -> None:
    with (
        pytest.raises(ValueError, match="pages"),
        portal_run("PPIP", RunMode.MAIN) as run,
    ):
        run.progress(pages=1)


def test_progress_keeps_the_lock_alive(redis_client: Redis) -> None:
    with portal_run("PPIP", RunMode.MAIN) as run:
        (key,) = redis_client.keys("*")
        redis_client.pexpire(key, 5000)
        run.progress(pages_visited=1)
        assert redis_client.pttl(key) > 60_000


def test_a_run_that_lost_its_lock_stops(redis_client: Redis) -> None:
    with (
        pytest.raises(LockLost),
        portal_run("PPIP", RunMode.MAIN) as run,
    ):
        redis_client.flushdb()  # as if the TTL had passed
        run.progress(pages_visited=1)
    assert CrawlRun.objects.get().status == "FAILED"


def test_a_run_left_by_a_crash_is_closed_by_the_next_one() -> None:
    started = datetime.now(UTC) - timedelta(hours=2)
    crashed = CrawlRun.objects.create(
        portal="PPIP", mode="MAIN", started_at=started, status="RUNNING"
    )
    other = CrawlRun.objects.create(
        portal="EGP", mode="MAIN", started_at=started, status="RUNNING"
    )
    with portal_run("PPIP", RunMode.CATCH_UP):
        crashed.refresh_from_db()
        assert crashed.status == "FAILED"
        assert crashed.finished_at is not None
        assert "did not finish" in (crashed.notes or "")
    other.refresh_from_db()
    assert other.status == "RUNNING"  # another portal: not ours to close


def test_a_run_closed_by_its_successor_stays_as_it_was(redis_client: Redis) -> None:
    with portal_run("PPIP", RunMode.MAIN) as slow:
        redis_client.flushdb()
        with portal_run("PPIP", RunMode.CATCH_UP):
            pass
    row = CrawlRun.objects.get(pk=slow.row.pk)
    assert row.status == "FAILED"  # not turned into SUCCEEDED by the late finish
