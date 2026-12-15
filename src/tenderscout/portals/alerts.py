"""The "Portal halted" alert (§3.1 R4, §17.2)."""

from __future__ import annotations

import logging

from django.db import transaction

from common.logging import log_event
from tenderscout.db.models import Notification
from tenderscout.portals.base import PortalStop
from tenderscout.scheduling.runs import PortalRun, RunStatus

# Roles, not addresses: the senders look those up in the settings.
RECIPIENTS = (("telegram", "OWNER"), ("email", "SYSTEM_ADMIN"))

logger = logging.getLogger("tenderscout.portals")


def halt(run: PortalRun, stop: PortalStop) -> None:
    """End the run as HALTED and queue one alert per recipient. The rows wait as PENDING for the
    Telegram (FR-043) and email (FR-032) senders."""
    payload = {"portal": run.row.portal, "run_id": run.row.pk, "reason": str(stop)}
    with transaction.atomic():
        run.finish(RunStatus.HALTED, str(stop))
        _queue("portal_halted", payload)
    log_event(
        logger,
        "portal.halted",
        level=logging.ERROR,
        portal=run.row.portal,
        reason=str(stop),
    )


MAX_PLACES = 20


def schema_drift(run: PortalRun, places: list[str]) -> None:
    """Some records could not be read and were left out; the run went on (§4). One alert per
    run, naming where: field names only, never text of the page."""
    payload = {
        "portal": run.row.portal,
        "run_id": run.row.pk,
        "count": len(places),
        "places": places[:MAX_PLACES],
    }
    _queue("portal_schema_drift", payload)
    log_event(
        logger,
        "portal.schema_drift",
        level=logging.ERROR,
        portal=run.row.portal,
        count=len(places),
    )


def _queue(template: str, payload: dict[str, object]) -> None:
    Notification.objects.bulk_create(
        Notification(
            channel=channel,
            recipient=recipient,
            template=template,
            payload=payload,
            status="PENDING",
        )
        for channel, recipient in RECIPIENTS
    )
