"""The record of every run of a portal: one `crawl_run` row (§6.1, §7).

    with portal_run("PPIP", RunMode.MAIN) as run:
        ...
        run.progress(pages_visited=1, tenders_seen=20)

Leaving the block ends the run as SUCCEEDED, an exception ends it as FAILED, and
`run.finish(RunStatus.HALTED, reason)` ends it for a stop condition (§3.1 R4).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from enum import StrEnum

from django.db.models import QuerySet
from django.utils import timezone

from tenderscout.db.models import CrawlRun
from tenderscout.scheduling.locks import PortalLock

COUNTERS = (
    "pages_visited",
    "tenders_seen",
    "tenders_new",
    "docs_downloaded",
    "errors",
)


class RunMode(StrEnum):
    MAIN = "MAIN"
    CATCH_UP = "CATCH_UP"
    HISTORY = "HISTORY"
    MIDDAY = "MIDDAY"
    ONE_TENDER = "ONE_TENDER"  # /promote (FR-017)


class RunStatus(StrEnum):
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    HALTED = "HALTED"  # a stop condition of the portal (§3.1 R4)
    SKIPPED = "SKIPPED"  # nothing was read, and that is not a success


class PortalRun:
    """A run in progress. Get one from `portal_run`."""

    def __init__(self, row: CrawlRun, lock: PortalLock) -> None:
        self.row = row
        self._lock = lock

    def progress(self, **counters: int) -> None:
        """Add to the counters and keep the portal's lock. Call it after every page; raises
        LockLost when the run must stop because another one may have started."""
        unknown = sorted(set(counters) - set(COUNTERS))
        if unknown:
            raise ValueError(f"unknown counters: {', '.join(unknown)}")
        self._lock.renew()
        for name, count in counters.items():
            setattr(self.row, name, getattr(self.row, name) + count)
        self.row.save(update_fields=list(counters))

    def finish(self, status: RunStatus, notes: str | None = None) -> None:
        """End the run, once: a row that is already closed stays as it is."""
        if status is RunStatus.RUNNING:
            raise ValueError("a run cannot finish as RUNNING")
        _close(CrawlRun.objects.filter(pk=self.row.pk), status, notes)


def _close(rows: QuerySet[CrawlRun], status: RunStatus, notes: str | None) -> None:
    rows.filter(status=RunStatus.RUNNING).update(
        status=status, finished_at=timezone.now(), notes=notes
    )


@contextmanager
def portal_run(portal: str, mode: RunMode) -> Iterator[PortalRun]:
    """Take the portal's lock and record the run; raises PortalBusy, and records nothing, while
    another run of the portal is in progress."""
    lock = PortalLock(portal)
    lock.acquire()
    try:
        # We hold the lock, so a run still marked RUNNING was cut off by a crash.
        _close(
            CrawlRun.objects.filter(portal=portal),
            RunStatus.FAILED,
            "The run did not finish: its worker stopped or lost the lock",
        )
        row = CrawlRun.objects.create(
            portal=portal,
            mode=mode,
            started_at=timezone.now(),
            status=RunStatus.RUNNING,
            **dict.fromkeys(COUNTERS, 0),
        )
        run = PortalRun(row, lock)
        try:
            yield run
        except BaseException as exc:
            # The class only: a message may hold text of a web page.
            run.finish(RunStatus.FAILED, type(exc).__name__)
            raise
        run.finish(RunStatus.SUCCEEDED)
    finally:
        lock.release()
