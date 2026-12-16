"""Scheduled crawls (§8.1): one run per portal, one portal after the other.

The main run reads the active tenders of PPIP (FR-009) and e-GP (FR-011). A run with no crawler yet
(history and midday) is recorded as SKIPPED, so that nothing takes it for a night that was read.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from functools import partial

from celery import shared_task
from django.conf import settings

from common.logging import log_event
from tenderscout.db.models import TenderSource
from tenderscout.documents.handover import send_documents
from tenderscout.portals.egp import adapter as egp
from tenderscout.portals.ppip import adapter as ppip
from tenderscout.scheduling.locks import PortalBusy
from tenderscout.scheduling.runs import PortalRun, RunMode, RunStatus, portal_run

logger = logging.getLogger("tenderscout.tasks")


def _portals() -> tuple[str, ...]:
    """PPIP first, then e-GP unless its adapter is switched off (§3.1.1)."""
    enabled = settings.TENDERSCOUT_ENV.crawl.egp_enabled
    return ("PPIP", "EGP") if enabled else ("PPIP",)


def _crawl(run: PortalRun) -> None:
    if run.row.mode != RunMode.MAIN:
        run.finish(RunStatus.SKIPPED, "The crawler is not built yet (FR-010, FR-012)")
    elif run.row.portal == "PPIP":
        ppip.read_active(run)
    else:
        egp.read_active(run)


def _run_portals(mode: RunMode, only: str | None = None) -> None:
    """A portal that is busy or fails does not keep the other from being read."""
    for portal in _portals():
        if only not in (None, portal):
            continue
        _run_portal(portal, mode, _crawl)


def _run_portal(portal: str, mode: RunMode, read: Callable[[PortalRun], None]) -> None:
    try:
        with portal_run(portal, mode) as run:
            read(run)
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
def main_run(portal: str | None = None) -> None:
    """Both portals, or the one whose own time it is (EGP_RUN_CRON)."""
    _run_portals(RunMode.MAIN, portal)
    send_documents()  # what could not be sent earlier, for example without the job queue


@shared_task(name="crawl.fetch_tender")
def fetch_tender(tender_id: int) -> None:
    """One tender that the owner promoted (§9.1). If its portal is busy or fails, the next main
    run fetches it."""
    sources = TenderSource.objects.filter(tender_id=tender_id)
    keys = dict(sources.values_list("portal", "portal_key"))
    for portal in _portals():
        if portal in keys:
            _run_portal(portal, RunMode.ONE_TENDER, partial(_read_one, keys[portal]))


def _read_one(key: str, run: PortalRun) -> None:
    (ppip if run.row.portal == "PPIP" else egp).read_one(run, key)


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
