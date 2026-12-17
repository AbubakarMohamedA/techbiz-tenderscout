"""The alerts "Portal halted" and "Schema drift" (§3.1 R4, §17.2). A portal may be read every hour, so
the same thing about it is told once in 24 hours."""

from __future__ import annotations

import logging
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from common.logging import log_event
from tenderscout.db.models import CrawlRun, Notification
from tenderscout.monitoring.alerts import PORTAL_HALTED, SCHEMA_DRIFT, raise_alert
from tenderscout.portals.base import PortalStop
from tenderscout.scheduling.runs import PortalRun, RunStatus

QUIET = timedelta(hours=24)
MAX_PLACES = 20

logger = logging.getLogger("tenderscout.portals")


def halt(run: PortalRun, stop: PortalStop) -> None:
    """End the run as HALTED and alert the owner and the System Admin."""
    payload = {"portal": run.row.portal, "run_id": run.row.pk, "reason": str(stop)}
    with transaction.atomic():
        run.finish(RunStatus.HALTED, str(stop))
        if not _told_lately(run, PORTAL_HALTED, payload__reason=str(stop)):
            raise_alert(PORTAL_HALTED, payload)
    log_event(
        logger,
        "portal.halted",
        level=logging.ERROR,
        portal=run.row.portal,
        reason=str(stop),
    )


def schema_drift(run: PortalRun, places: list[str]) -> None:
    """Some records could not be read and were left out; the run went on (§4). One alert per
    run at most, naming where: field names only, never text of the page."""
    payload = {
        "portal": run.row.portal,
        "run_id": run.row.pk,
        "count": len(places),
        "places": places[:MAX_PLACES],
    }
    if not _told_lately(run, SCHEMA_DRIFT):
        raise_alert(SCHEMA_DRIFT, payload)
    log_event(
        logger,
        "portal.schema_drift",
        level=logging.ERROR,
        portal=run.row.portal,
        count=len(places),
    )


def _told_lately(run: PortalRun, template: str, **same: str) -> bool:
    """Whether a run of this portal in the last 24 hours raised this alert."""
    lately = CrawlRun.objects.filter(
        portal=run.row.portal, started_at__gt=timezone.now() - QUIET
    )
    told = Notification.objects.filter(
        template=template,
        payload__run_id__in=list(lately.values_list("pk", flat=True)),
        **same,
    )
    return told.exists()
