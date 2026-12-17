"""Made-up days of the bot for the monitoring tests (FR-047)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from tenderscout.db.models import AuditLog, CrawlRun, Notification
from tests.board.nights import at

MORNING = "2026-12-17 08:00"  # a Thursday
PORTALS = ("PPIP", "EGP")


def read(portal: str, started: str, **values: Any) -> CrawlRun:
    """A run of half an hour that found three new tenders, unless `values` say otherwise."""
    begun = at(started)
    known = {
        "mode": "MAIN",
        "status": "SUCCEEDED",
        "tenders_new": 3,
        "finished_at": begun + timedelta(minutes=30),
    }
    row: CrawlRun = CrawlRun.objects.create(
        portal=portal, started_at=begun, **(known | values)
    )
    return row


def all_well(*portals: str) -> None:
    """Read in the night before and in the last one, with new tenders."""
    for portal in portals or PORTALS:
        read(portal, "2026-12-16 00:00")
        read(portal, "2026-12-17 00:00")


def document_read(number: int, outcome: str, when: str = "2026-12-17 01:00") -> None:
    """The audit row of one reading of document `number`."""
    AuditLog.objects.create(
        at=at(when),
        actor="SYSTEM",
        action="EXTRACTION",
        entity="document",
        entity_id=str(number),
        details={"outcome": outcome},
    )


def message_row(attempts: int, **values: Any) -> Notification:
    """A message that failed `attempts` times and is tried again."""
    known = {
        "channel": "email",
        "template": "TENDER_EMAIL",
        "status": "PENDING",
        "error": "SMTPServerDisconnected",
        "payload": {"attempts": attempts},
    }
    row: Notification = Notification.objects.create(**(known | values))
    return row


def raised(template: str = "") -> list[Notification]:
    """The system alerts, oldest first; all of them, or those of one template."""
    rows = Notification.objects.filter(recipient__in=["OWNER", "SYSTEM_ADMIN"])
    if template:
        rows = rows.filter(template=template)
    return list(rows.order_by("id"))
