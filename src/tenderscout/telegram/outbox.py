"""Sends what other parts of the bot leave for the owner in `notification`: Claude paused, a portal
halted, register dates, checklist changes, an e-mail that failed (§14.4, §17.2).

Such a message is one text, sent by the bot's own loop. The states of a row are those of
`notify.delivery`; the alerts about tenders are claimed and sent there.
"""

from __future__ import annotations

from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from tenderscout import audit
from tenderscout.db.models import Notification, Tender
from tenderscout.notify.delivery import (
    FAILED,
    FAILURES,
    LEASE,
    MAX_ATTEMPTS,
    PENDING,
    SENDING,
    SENT,
    TELEGRAM,
    UNKNOWN,
    kind_of,
)
from tenderscout.notify.subject import about
from tenderscout.telegram.alert import ALERT, CANCELLED
from tenderscout.telegram.api import TelegramApi, TelegramError
from tenderscout.telegram.messages import cut

PER_ROUND = 20  # between two looks at what the owner typed
REFUSED = (401, 404)  # the token is wrong or was revoked
BACK_OFF = (timedelta(minutes=1), timedelta(minutes=5), timedelta(minutes=30))
PORTALS = {"EGP": "e-GP", "PPIP": "PPIP"}


def deliver_waiting(api: TelegramApi, owner_id: int) -> None:
    """The oldest first. One that fails waits for its next try; the others go on. With a token that
    Telegram refuses nothing is lost: the row stays as it was, and the error is raised."""
    _give_up_interrupted()
    for _ in range(PER_ROUND):
        row = _claim()
        if row is None:
            return
        try:
            message_id = api.send(owner_id, cut(_text(row)))
        except TelegramError as error:
            if error.status in REFUSED:
                _settle(row, PENDING)
                raise
            _failed(row, error)
        else:
            _arrived(row, message_id)


def _claim() -> Notification | None:
    now = timezone.now().isoformat()
    due = Q(payload__not_before__isnull=True) | Q(payload__not_before__lte=now)
    with transaction.atomic():
        row: Notification | None = (
            Notification.objects.select_for_update(skip_locked=True)
            .filter(due, channel=TELEGRAM, status=PENDING)
            .exclude(template__in=[ALERT, CANCELLED])
            .order_by("id")
            .first()
        )
        if row:
            row.payload = (row.payload or {}) | {"claimed_at": now}
            _settle(row, SENDING)
    return row


def _give_up_interrupted() -> None:
    """The bot stopped while sending: the message may have arrived, so it is not sent again."""
    old = (timezone.now() - LEASE).isoformat()
    Notification.objects.filter(
        channel=TELEGRAM, status=SENDING, payload__claimed_at__lt=old
    ).exclude(template__in=[ALERT, CANCELLED]).update(
        status=UNKNOWN, error="interrupted while sending"
    )


def _failed(row: Notification, error: TelegramError) -> None:
    if error.unsure:
        _settle(row, UNKNOWN, kind_of(error))
        return
    attempts = row.payload.get("attempts", 0) + 1
    row.payload["attempts"] = attempts
    if attempts < MAX_ATTEMPTS:
        wait = BACK_OFF[attempts - 1]
        row.payload["not_before"] = (timezone.now() + wait).isoformat()
    _settle(row, PENDING if attempts < MAX_ATTEMPTS else FAILED, kind_of(error))


def _arrived(row: Notification, message_id: int) -> None:
    row.provider_message_id, row.sent_at = str(message_id), timezone.now()
    with transaction.atomic():
        _settle(row, SENT)
        audit.record(
            audit.Action.MESSAGE,
            actor=audit.SYSTEM,
            entity="notification",
            entity_id=row.pk,
            tender_id=row.tender_id,
            details={"channel": TELEGRAM, "template": row.template},
        )


def _settle(row: Notification, status: str, error: str | None = None) -> None:
    row.status, row.error = status, error
    row.save()


def _text(row: Notification) -> str:
    payload = row.payload
    if text := payload.get("text"):
        # A failed channel names its tender by number only.
        tender = (
            row.template in FAILURES.values()
            and Tender.objects.filter(pk=row.tender_id).first()
        )
        return f"{about(tender)}\n{text}" if tender else str(text)
    portal = PORTALS.get(payload.get("portal", ""), "A portal")
    if row.template == "portal_halted":
        return (
            f"⚠ {portal} halted: {payload['reason']}. The bot stopped reading it for this run."
            " Look at the portal yourself before you send /rerun."
        )
    if row.template == "portal_schema_drift":
        places = "\n".join(f"- {place}" for place in payload["places"])
        return (
            f"⚠ {portal} looks different: {payload['count']} records could not be read and were"
            f" left out.\n{places}"
        )
    return f"⚠ The bot left a message without words: {row.template}."
