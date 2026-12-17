"""Sends e-mails once (§14.4). One `notification` row per (tender, pack version, channel, recipient,
template) is claimed before the first byte goes out and settled after the last:

    SENDING   a worker is at it
    SENT      the mail server took every part
    PENDING   it failed and is tried again
    FAILED    it failed `MAX_ATTEMPTS` times; the owner is told
    UNKNOWN   the worker died while sending: it may have arrived, so it is never sent again

Every e-mail is sent outside a transaction: a rollback would forget that it went.
"""

from __future__ import annotations

import smtplib
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any

from django.core.mail import EmailMessage
from django.db import transaction
from django.utils import timezone

from tenderscout import audit
from tenderscout.db.models import Notification, Tender

CHANNEL = "email"
TENDER, CANCELLED, DIGEST = (
    "TENDER_EMAIL",
    "TENDER_CANCELLED_EMAIL",
    "NOTHING_TO_BUILD_DIGEST",
)
FAILURE = "EMAIL_FAILED"  # what the owner is told on Telegram
PENDING, SENDING, SENT, FAILED, UNKNOWN = (
    "PENDING",
    "SENDING",
    "SENT",
    "FAILED",
    "UNKNOWN",
)
MAX_ATTEMPTS = 4  # the first and three retries
LEASE = timedelta(minutes=15)  # longer than one part can take


class Sent(StrEnum):
    """What came of it for everybody together."""

    SENT = "SENT"
    NOTHING = "NOTHING"  # nothing new to say to anybody
    DIGEST = "DIGEST"  # nothing to build: `send_digest` tells it
    OFF = "OFF"  # the channel is off
    AGAIN = "AGAIN"  # somebody did not get it yet: call again later
    FAILED = "FAILED"  # somebody will not get it, and the owner is told


@dataclass(frozen=True)
class Key:
    """The idempotency key of §14.4, for one or more tenders told in the same e-mail."""

    tenders: tuple[tuple[int, int], ...]  # id and pack version
    template: str
    recipient: str

    @classmethod
    def of(cls, tender_id: int, version: int, template: str, recipient: str) -> Key:
        return cls(((tender_id, version),), template, recipient)


@dataclass
class Tally:
    sent: int = 0
    again: int = 0
    failed: int = 0
    unknown: int = 0
    tenders: set[int] = field(default_factory=set)

    @property
    def result(self) -> Sent:
        if self.again:
            return Sent.AGAIN
        if self.failed or self.unknown:
            return Sent.FAILED
        return Sent.SENT if self.sent else Sent.NOTHING

    def tell_owner(self) -> None:
        for count, said in (
            (self.failed, f"was refused {MAX_ATTEMPTS} times"),
            (self.unknown, "was interrupted and may or may not have arrived"),
        ):
            if count:
                people = "1 person" if count == 1 else f"{count} people"
                for tender_id in sorted(self.tenders):
                    alert(tender_id, f"The e-mail to {people} {said}.")


def is_settled(key: Key) -> bool:
    """Whether there is nothing left to do, without claiming it."""
    rows = [_row(key, *one) for one in key.tenders]
    return all(row and row.status in (SENT, UNKNOWN) for row in rows)


def deliver(
    key: Key,
    messages: Sequence[EmailMessage],
    tally: Tally,
    *,
    plan: list[list[str]] | None = None,
    **facts: Any,
) -> None:
    """Send the parts in order. `plan` names what each part carries: a retry goes on after the last
    part that went, unless the plan is another one now. `facts` are kept in the payload."""
    facts |= {"parts": len(messages), "plan": plan or []}
    rows = _claim(key, facts, tally)
    if not rows:
        return
    done = rows[0].payload["parts_sent"]
    try:
        for message in messages[done:]:
            message.to = [key.recipient]
            message.send(using="default")
            done += 1
            _save(rows, parts_sent=done, claimed_at=timezone.now().isoformat())
    except (smtplib.SMTPException, OSError) as error:
        _failed(rows, error, tally)
        return
    message_id = messages[0].extra_headers["Message-ID"]
    _arrived(rows, message_id)
    tally.sent += 1


def alert(tender_id: int, text: str) -> None:
    """For the owner's bot (FR-043). Without addresses: the row of each e-mail has them."""
    Notification.objects.create(
        tender_id=tender_id,
        channel="telegram",
        recipient="OWNER",
        template=FAILURE,
        status=PENDING,
        payload={"text": text},
    )


def _claim(key: Key, facts: dict[str, Any], tally: Tally) -> list[Notification]:
    """The rows, now SENDING; none when there is nothing to send, or another worker has them."""
    with transaction.atomic():
        ids = sorted(tender_id for tender_id, _ in key.tenders)
        list(Tender.objects.select_for_update().filter(pk__in=ids).order_by("pk"))
        rows = [_row(key, *one) or _new(key, *one) for one in key.tenders]
        if any(row.status in (SENT, UNKNOWN) for row in rows):
            return []
        claimed = [row for row in rows if row.status == SENDING]
        if claimed:
            if all(_is_stale(row) for row in claimed):
                _settle(claimed, UNKNOWN, error="interrupted while sending")
                tally.unknown += 1
                tally.tenders.update(row.tender_id for row in claimed if row.tender_id)
            return []
        for row in rows:
            same = row.payload.get("plan") == facts["plan"]
            going_on = row.payload.get("parts_sent", 0) if same else 0
            row.status = SENDING
            row.payload |= facts | {
                "parts_sent": going_on,
                "claimed_at": timezone.now().isoformat(),
            }
            row.save()
        return rows


def _row(key: Key, tender_id: int, version: int) -> Notification | None:
    return Notification.objects.filter(
        tender_id=tender_id,
        channel=CHANNEL,
        recipient__iexact=key.recipient,
        template=key.template,
        payload__pack_version=version,
    ).first()


def _new(key: Key, tender_id: int, version: int) -> Notification:
    return Notification(
        tender_id=tender_id,
        channel=CHANNEL,
        recipient=key.recipient,
        template=key.template,
        status=PENDING,
        payload={"pack_version": version, "attempts": 0},
    )


def _is_stale(row: Notification) -> bool:
    claimed = datetime.fromisoformat(row.payload["claimed_at"])
    return timezone.now() - claimed > LEASE


def _failed(rows: list[Notification], error: Exception, tally: Tally) -> None:
    """The server's words may hold the address, so only their kind is kept."""
    code = getattr(error, "smtp_code", None)
    words = type(error).__name__ + (f" {code}" if code else "")
    attempts = rows[0].payload.get("attempts", 0) + 1
    _save(rows, attempts=attempts)
    if attempts < MAX_ATTEMPTS:
        _settle(rows, PENDING, error=words)
        tally.again += 1
        return
    _settle(rows, FAILED, error=words)
    tally.failed += 1
    tally.tenders.update(row.tender_id for row in rows if row.tender_id)


def _arrived(rows: list[Notification], message_id: str) -> None:
    with transaction.atomic():
        for row in rows:
            row.provider_message_id = message_id
            row.sent_at = timezone.now()
        _settle(rows, SENT, error=None)
        for row in rows:
            audit.record(
                audit.Action.MESSAGE,
                actor=audit.SYSTEM,
                entity="notification",
                entity_id=row.pk,
                tender_id=row.tender_id,
                details={
                    "channel": CHANNEL,
                    "template": row.template,
                    "pack_version": row.payload["pack_version"],
                    "parts": row.payload["parts"],
                },
            )


def _settle(rows: list[Notification], status: str, *, error: str | None) -> None:
    for row in rows:
        row.status, row.error = status, error
        row.save()


def _save(rows: list[Notification], **values: Any) -> None:
    for row in rows:
        row.payload |= values
        row.save(update_fields=["payload"])
