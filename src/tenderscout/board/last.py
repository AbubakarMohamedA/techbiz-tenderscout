"""The last board that went out, and what happened since: PPIP is read every hour, so tenders that
came in the day are new on the next board too (ADR 0051)."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

from django.db.models import Q

from tenderscout.board.ready import midnight
from tenderscout.db.models import AuditLog, Notification
from tenderscout.notify.delivery import SENT
from tenderscout.portals.ledger import ENTITY, Seen

EMAIL, TELEGRAM = "DEADLINE_BOARD_EMAIL", "DEADLINE_BOARD_TELEGRAM"


@dataclass(frozen=True)
class Last:
    since: dt.datetime  # when it was made; without one, the midnight before
    # The tenders on it, with the closing date it showed.
    closings: dict[int, dt.datetime | None] = field(default_factory=dict)


def last_board(night: dt.date) -> Last:
    """Of an earlier night, and one that arrived: what a lost one said, nobody knows."""
    sent = Notification.objects.filter(
        template__in=[EMAIL, TELEGRAM],
        status=SENT,
        payload__night__lt=night.isoformat(),
    )
    row = sent.order_by("-payload__night", "-id").first()
    if row is None:
        return Last(midnight(night))
    closings = {
        int(tender_id): dt.datetime.fromisoformat(at) if at else None
        for tender_id, at in row.payload["closings"].items()
    }
    return Last(dt.datetime.fromisoformat(row.payload["as_of"]), closings)


def changed_since(moment: dt.datetime) -> set[int]:
    """Tenders the read-once ledger evaluated again because something changed (ADR 0036)."""
    rows = AuditLog.objects.filter(
        Q(details__seen=Seen.CHANGED), entity=ENTITY, at__gte=moment
    )
    return {int(tender_id) for tender_id in rows.values_list("entity_id", flat=True)}


def pinned_before(night: dt.date) -> int | None:
    """The Telegram message of the last earlier board, which is pinned until the next one."""
    rows = Notification.objects.filter(
        template=TELEGRAM,
        payload__night__lt=night.isoformat(),
        payload__first_id__isnull=False,
    )
    row = rows.order_by("-payload__night").first()
    first_id = row.payload["first_id"] if row else None
    return int(first_id) if first_id else None
