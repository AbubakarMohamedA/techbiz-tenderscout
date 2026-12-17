"""The `notification` rows behind an idempotency key (§14.4)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from tenderscout.db.models import Notification

if TYPE_CHECKING:
    from tenderscout.notify.delivery import Key


def find(key: Key, tender_id: int | None, version: int) -> Notification | None:
    marks = {f"payload__{name}": value for name, value in key.marks(version).items()}
    return Notification.objects.filter(
        tender_id=tender_id,
        channel=key.channel,
        recipient__iexact=key.recipient,
        template=key.template,
        **marks,
    ).first()


def new(key: Key, tender_id: int | None, version: int) -> Notification:
    """Not saved yet: the claim does that."""
    return Notification(
        tender_id=tender_id,
        channel=key.channel,
        recipient=key.recipient,
        template=key.template,
        payload=key.marks(version) | {"attempts": 0},
    )


def settle(rows: list[Notification], status: str, *, error: str | None) -> None:
    for row in rows:
        row.status, row.error = status, error
        row.save()


def save(rows: list[Notification], **values: Any) -> None:
    for row in rows:
        row.payload |= values
        row.save(update_fields=["payload"])
