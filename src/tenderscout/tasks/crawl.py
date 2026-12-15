"""Scheduled crawls (§8.1): one run per portal, one portal after the other.

PPIP's main run reads its active tenders (FR-009). A run with no crawler yet (e-GP until FR-011,
PPIP's history and midday runs) is recorded as SKIPPED, so that nothing takes it for a night that
was read.
"""

from __future__ import annotations

import logging

from celery import shared_task
from django.conf import settings

from common.logging import log_event
from tenderscout.portals.ppip import adapter as ppip
from tenderscout.scheduling.locks import PortalBusy
from tenderscout.scheduling.runs import PortalRun, RunMode, RunStatus, portal_run

logger = logging.getLogger("tenderscout.tasks")


def _portals() -> tuple[str, ...]:
    """PPIP first, then e-GP unless its adapter is switched off (§3.1.1)."""
    egp = settings.TENDERSCOUT_ENV.crawl.egp_enabled
    return ("PPIP", "EGP") if egp else ("PPIP",)


def _crawl(run: PortalRun) -> None:
    if run.row.portal == "PPIP" and run.row.mode == RunMode.MAIN:
        ppip.read_active(run)
        return
    run.finish(RunStatus.SKIPPED, "The crawler is not built yet (FR-010, FR-011)")


def _run_portals(mode: RunMode) -> None:
    """A portal that is busy or fails does not keep the other from being read."""
    for portal in _portals():
        try:
            with portal_run(portal, mode) as run:
                _crawl(run)
        except PortalBusy:
            log_event(logger, "run.refused", portal=portal, mode=mode.value)
        except Exception as exc:
            log_event(
                logger,
                "run.failed",
                level=logging.ERROR,
                exc=exc,
                portal=portal,
                mode=mode.value,
            )


@shared_task(name="crawl.main_run")
def main_run() -> None:
    _run_portals(RunMode.MAIN)


@shared_task(name="crawl.catch_up")
def catch_up() -> None:
    """Only for a portal whose main run failed (§8.5). FR-016 decides which; until then no run
    starts, as reading a portal twice in a night needs a reason."""
    log_event(logger, "task.not_built", code="FR-016")


@shared_task(name="crawl.history")
def history() -> None:
    _run_portals(RunMode.HISTORY)


@shared_task(name="crawl.midday_check")
def midday_check() -> None:
    _run_portals(RunMode.MIDDAY)
