"""Sends e-mails and Telegram alerts once (§14.4). One `notification` row per (tender, pack
version, channel, recipient, template) is claimed before the first byte goes out and settled
after the last. The Deadline Board has a row of no tender, one per night:

    SENDING   a worker is at it
    SENT      the mail server, or Telegram, took every part
    PENDING   it failed and is tried again
    FAILED    it failed `MAX_ATTEMPTS` times; the owner is told
    UNKNOWN   it was cut off while sending: it may have arrived, so it is never sent again

Everything is sent outside a transaction: a rollback would forget that it went.
"""

from __future__ import annotations

import smtplib
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from enum import StrEnum
from functools import partial
from typing import Any

from django.core.mail import EmailMessage
from django.db import transaction
from django.utils import timezone

from tenderscout import audit
from tenderscout.db.advisory import lock_for_transaction
from tenderscout.db.models import Notification, Tender
from tenderscout.notify.stored import find, new, save, settle
from tenderscout.telegram.api import TelegramError

CHANNEL = "email"
TELEGRAM, OWNER = "telegram", "OWNER"
TENDER, CANCELLED, DIGEST = (
    "TENDER_EMAIL",
    "TENDER_CANCELLED_EMAIL",
    "NOTHING_TO_BUILD_DIGEST",
)
# What the owner is told on Telegram when a channel fails.
FAILURES = {CHANNEL: "EMAIL_FAILED", TELEGRAM: "TELEGRAM_FAILED"}
PENDING, SENDING, SENT, FAILED, UNKNOWN = (
    "PENDING",
    "SENDING",
    "SENT",
    "FAILED",
    "UNKNOWN",
)
MAX_ATTEMPTS = 4  # the first and three retries
LEASE = timedelta(minutes=15)  # longer than one part can take
_LOCK_SPACE = 1404  # of the advisory locks: §14.4

_AUDITED = ("pack_version", "night", "parts")  # of the payload

# Sends one part and returns the provider's message ID. It is given the ID of the first part, or
# None when it is the first itself.
type Send = Callable[[str | None], str]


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

    tenders: tuple[tuple[int | None, int], ...]  # id and pack version
    template: str
    recipient: str
    channel: str = CHANNEL
    night: date | None = None  # of a Deadline Board, which is about no one tender

    @classmethod
    def of(cls, tender_id: int, version: int, template: str, recipient: str) -> Key:
        return cls(((tender_id, version),), template, recipient)

    @classmethod
    def for_owner(cls, tender_id: int, version: int, template: str) -> Key:
        """On Telegram, which has one receiver."""
        return cls(((tender_id, version),), template, OWNER, TELEGRAM)

    @classmethod
    def of_night(cls, night: date, template: str, recipient: str, channel: str) -> Key:
        return cls(((None, 0),), template, recipient, channel, night)

    def marks(self, version: int) -> dict[str, Any]:
        """What tells the rows of one tender, or of the board, apart. Kept in the payload."""
        if self.night:
            return {"night": self.night.isoformat()}
        return {"pack_version": version}


@dataclass
class Tally:
    channel: str = CHANNEL
    sent: int = 0
    again: int = 0
    failed: int = 0
    unknown: int = 0
    tenders: set[int | None] = field(default_factory=set)  # None: the Deadline Board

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
                what = "The alert on Telegram"
                if self.channel == CHANNEL:
                    what = f"The e-mail to {people}"
                for tender_id in sorted(self.tenders, key=lambda pk: pk or 0):
                    text = f"{what} {said}."
                    if tender_id is None:
                        text = f"Deadline Board: {text[0].lower()}{text[1:]}"
                    alert(tender_id, text, self.channel)


def is_settled(key: Key) -> bool:
    """Whether there is nothing left to do, without claiming it."""
    return _all_are(key, SENT, UNKNOWN)


def is_over(key: Key) -> bool:
    """Whether nobody will try it again: it went, or it failed for good."""
    return _all_are(key, SENT, UNKNOWN, FAILED)


def _all_are(key: Key, *statuses: str) -> bool:
    rows = [find(key, *one) for one in key.tenders]
    return all(row and row.status in statuses for row in rows)


def deliver(
    key: Key,
    messages: Sequence[EmailMessage],
    tally: Tally,
    *,
    plan: list[list[str]] | None = None,
    **facts: Any,
) -> None:
    """Send the parts of an e-mail in order."""
    sends = [partial(_mail, message, key.recipient) for message in messages]
    send_parts(key, sends, tally, plan=plan, **facts)


def _mail(message: EmailMessage, recipient: str, first: str | None) -> str:
    """The parts name the first one in their headers already."""
    message.to = [recipient]
    message.send(using="default")
    return str(message.extra_headers["Message-ID"])


def send_parts(
    key: Key,
    sends: Sequence[Send],
    tally: Tally,
    *,
    plan: list[list[str]] | None = None,
    **facts: Any,
) -> None:
    """Send the parts in order. `plan` names what each part carries: a retry goes on after the last
    part that went, unless the plan is another one now. `facts` are kept in the payload."""
    facts |= {"parts": len(sends), "plan": plan or []}
    rows = _claim(key, facts, tally)
    if not rows:
        return
    done = rows[0].payload["parts_sent"]
    first = rows[0].payload.get("first_id") if done else None
    try:
        for send in sends[done:]:
            sent_id = send(first)
            first = first or sent_id
            done += 1
            now = timezone.now().isoformat()
            save(rows, parts_sent=done, first_id=first, claimed_at=now)
    except (smtplib.SMTPException, OSError, TelegramError) as error:
        if isinstance(error, TelegramError) and error.unsure:
            _cut_off(rows, tally)
        else:
            _failed(rows, error, tally)
        return
    _arrived(rows, str(first))
    tally.sent += 1


def alert(
    tender_id: int | None, text: str, channel: str = CHANNEL, **facts: Any
) -> None:
    """For the owner's bot (FR-043). Without addresses: the row of each e-mail has them."""
    Notification.objects.create(
        tender_id=tender_id,
        channel=TELEGRAM,
        recipient=OWNER,
        template=FAILURES[channel],
        status=PENDING,
        payload={"text": text} | facts,
    )


def _claim(key: Key, facts: dict[str, Any], tally: Tally) -> list[Notification]:
    """The rows, now SENDING; none when there is nothing to send, or another worker has them."""
    with transaction.atomic():
        if key.night:
            lock_for_transaction(_LOCK_SPACE, key.night.toordinal())
        ids = sorted(tender_id for tender_id, _ in key.tenders if tender_id)
        list(Tender.objects.select_for_update().filter(pk__in=ids).order_by("pk"))
        rows = [find(key, *one) or new(key, *one) for one in key.tenders]
        if any(row.status in (SENT, UNKNOWN) for row in rows):
            return []
        claimed = [row for row in rows if row.status == SENDING]
        if claimed:
            if all(_is_stale(row) for row in claimed):
                _cut_off(claimed, tally)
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


def _is_stale(row: Notification) -> bool:
    claimed = datetime.fromisoformat(row.payload["claimed_at"])
    return timezone.now() - claimed > LEASE


def _cut_off(rows: list[Notification], tally: Tally) -> None:
    settle(rows, UNKNOWN, error="interrupted while sending")
    tally.unknown += 1
    tally.tenders.update(row.tender_id for row in rows)


def _failed(rows: list[Notification], error: Exception, tally: Tally) -> None:
    words = kind_of(error)
    attempts = rows[0].payload.get("attempts", 0) + 1
    save(rows, attempts=attempts)
    if attempts < MAX_ATTEMPTS:
        settle(rows, PENDING, error=words)
        tally.again += 1
        return
    settle(rows, FAILED, error=words)
    tally.failed += 1
    tally.tenders.update(row.tender_id for row in rows)


def kind_of(error: Exception) -> str:
    """The server's words may hold the address, so only their kind and code are kept."""
    code = getattr(error, "smtp_code", None) or getattr(error, "status", None)
    return type(error).__name__ + (f" {code}" if code else "")


def _arrived(rows: list[Notification], message_id: str) -> None:
    with transaction.atomic():
        for row in rows:
            row.provider_message_id = message_id
            row.sent_at = timezone.now()
        settle(rows, SENT, error=None)
        for row in rows:
            audit.record(
                audit.Action.MESSAGE,
                actor=audit.SYSTEM,
                entity="notification",
                entity_id=row.pk,
                tender_id=row.tender_id,
                details={"channel": row.channel, "template": row.template}
                | {k: row.payload[k] for k in _AUDITED if k in row.payload},
            )
