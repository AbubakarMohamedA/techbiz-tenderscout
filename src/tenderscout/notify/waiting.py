"""Sends the messages of one text that other parts of the bot leave in `notification` (§14.4, §17.2):
the owner's on Telegram, the System Admin's by e-mail. Each is claimed before it goes and settled
after it, with the states of `notify.delivery`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta

from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from tenderscout import audit
from tenderscout.db.models import Notification
from tenderscout.notify.delivery import (
    FAILED,
    LEASE,
    MAX_ATTEMPTS,
    PENDING,
    SENDING,
    SENT,
    UNKNOWN,
    kind_of,
)

PER_ROUND = 20  # between two looks at what else there is to do
BACK_OFF = (timedelta(minutes=1), timedelta(minutes=5), timedelta(minutes=30))


@dataclass(frozen=True)
class Outbox:
    rows: QuerySet[Notification]  # of one channel, in any state
    send: Callable[[Notification], str]  # returns the provider's message ID
    errors: tuple[type[Exception], ...]  # what `send` raises when it did not work
    # After such an error nothing would go: the row stays as it was and the error is raised.
    refuses_all: Callable[[Exception], bool] = lambda error: False


def send_waiting(outbox: Outbox) -> None:
    """The oldest first. One that fails waits for its next try; the others go on."""
    _give_up_interrupted(outbox.rows)
    for _ in range(PER_ROUND):
        row = _claim(outbox.rows)
        if row is None:
            return
        try:
            message_id = outbox.send(row)
        except outbox.errors as error:
            if outbox.refuses_all(error):
                _settle(row, PENDING)
                raise
            _failed(row, error)
        else:
            _arrived(row, message_id)


def _claim(rows: QuerySet[Notification]) -> Notification | None:
    now = timezone.now().isoformat()
    due = Q(payload__not_before__isnull=True) | Q(payload__not_before__lte=now)
    with transaction.atomic():
        waiting = rows.select_for_update(skip_locked=True).filter(due, status=PENDING)
        row = waiting.order_by("id").first()
        if row:
            row.payload = (row.payload or {}) | {"claimed_at": now}
            _settle(row, SENDING)
    return row


def _give_up_interrupted(rows: QuerySet[Notification]) -> None:
    """The bot stopped while sending: the message may have arrived, so it is not sent again."""
    old = (timezone.now() - LEASE).isoformat()
    rows.filter(status=SENDING, payload__claimed_at__lt=old).update(
        status=UNKNOWN, error="interrupted while sending"
    )


def _failed(row: Notification, error: Exception) -> None:
    if getattr(error, "unsure", False):
        _settle(row, UNKNOWN, kind_of(error))
        return
    attempts = row.payload.get("attempts", 0) + 1
    row.payload["attempts"] = attempts
    if attempts < MAX_ATTEMPTS:
        wait = BACK_OFF[attempts - 1]
        row.payload["not_before"] = (timezone.now() + wait).isoformat()
    _settle(row, PENDING if attempts < MAX_ATTEMPTS else FAILED, kind_of(error))


def _arrived(row: Notification, message_id: str) -> None:
    row.provider_message_id, row.sent_at = message_id, timezone.now()
    with transaction.atomic():
        _settle(row, SENT)
        audit.record(
            audit.Action.MESSAGE,
            actor=audit.SYSTEM,
            entity="notification",
            entity_id=row.pk,
            tender_id=row.tender_id,
            details={"channel": row.channel, "template": row.template},
        )


def _settle(row: Notification, status: str, error: str | None = None) -> None:
    row.status, row.error = status, error
    row.save()
