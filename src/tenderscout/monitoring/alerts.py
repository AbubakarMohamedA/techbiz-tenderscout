"""System alerts (§17.2): one `notification` row for the owner, whose bot sends it, and one for the
System Admin, which `monitoring.email` sends. The rows name roles, never addresses."""

from __future__ import annotations

from typing import Any

from django.db import transaction
from django.utils import timezone

from tenderscout.db.advisory import lock_for_transaction
from tenderscout.db.models import Notification
from tenderscout.scheduling.portals import PORTAL_NAMES

SYSTEM_ADMIN = "SYSTEM_ADMIN"
RECIPIENTS = (("telegram", "OWNER"), ("email", SYSTEM_ADMIN))

PORTAL_HALTED = "portal_halted"
SCHEMA_DRIFT = "portal_schema_drift"
NO_NEW_TENDERS = "portal_no_new_tenders"
RUN_MISSED = "portal_run_missed"
UNREADABLE = "documents_unreadable"
DOCUMENTS_WAIT = "documents_waiting"
SENDING_FAILED = "sending_failed"
LLM_PAUSED, LLM_RESUMED = "llm_paused", "llm_resumed"
TOPICS_FAILED = "telegram_topics_failed"
BACKUP_FAILED = "backup_failed"

TITLES = {
    PORTAL_HALTED: "portal halted",
    SCHEMA_DRIFT: "portal looks different",
    NO_NEW_TENDERS: "no new tenders",
    RUN_MISSED: "portal not read",
    UNREADABLE: "documents could not be read",
    DOCUMENTS_WAIT: "documents are waiting",
    SENDING_FAILED: "messages could not be sent",
    LLM_PAUSED: "Claude paused",
    LLM_RESUMED: "Claude resumed",
    TOPICS_FAILED: "Telegram topics failed",
    BACKUP_FAILED: "backup failed",
}
_LOCK_SPACE = 1702  # of the advisory locks: §17.2


def raise_alert(template: str, payload: dict[str, Any], *, once: str = "") -> bool:
    """Tell both, now. With `once`, a second alert of the template with the same mark is not
    raised, and False is returned."""
    with transaction.atomic():
        if once:
            lock_for_transaction(_LOCK_SPACE, 0)
            told = Notification.objects.filter(template=template, payload__once=once)
            if told.exists():
                return False
            payload = payload | {"once": once}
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
    return True


def topics_failed() -> None:
    """For the nightly self-test of the private chat's topics (§14.6), which FR-079 builds."""
    text = (
        "⚠ Telegram topics: the nightly self-test could not post. The bot uses the fallback"
        " group until it can."
    )
    raise_alert(TOPICS_FAILED, {"text": text}, once=f"{timezone.localdate()}")


def documents_wait(reason: str) -> None:
    """The virus scanner or the parser is down (§16, ADR 0052): told once a day."""
    text = (
        f"⚠ Tender documents are waiting: {reason}. The bot opens no file without it, and tries"
        " again every hour."
    )
    raise_alert(DOCUMENTS_WAIT, {"text": text}, once=f"{timezone.localdate()}")


def words(row: Notification) -> str:
    """The alert as people read it, the same on both channels."""
    payload = row.payload or {}
    if text := payload.get("text"):
        return str(text)
    portal = PORTAL_NAMES.get(payload.get("portal", ""), "A portal")
    if row.template == PORTAL_HALTED:
        return (
            f"⚠ {portal} halted: {payload['reason']}. The bot stopped reading it for this run."
            " Look at the portal yourself before you send /rerun."
        )
    if row.template == SCHEMA_DRIFT:
        places = "\n".join(f"- {place}" for place in payload["places"])
        return (
            f"⚠ {portal} looks different: {payload['count']} records could not be read and were"
            f" left out.\n{places}"
        )
    return f"⚠ The bot left a message without words: {row.template}."
