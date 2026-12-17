"""Sends what other parts of the bot leave for the owner in `notification`: Claude paused, a portal
halted, register dates, checklist changes, an e-mail that failed (§14.4, §17.2).

Such a message is one text, sent by the bot's own loop with `notify.waiting`. The alerts about
tenders are claimed and sent by `notify.delivery`.
"""

from __future__ import annotations

from tenderscout.db.models import Notification, Tender
from tenderscout.monitoring.alerts import words
from tenderscout.notify.delivery import FAILURES, TELEGRAM
from tenderscout.notify.subject import about
from tenderscout.notify.waiting import PER_ROUND, Outbox, send_waiting
from tenderscout.telegram.alert import ALERT, CANCELLED
from tenderscout.telegram.api import TelegramApi, TelegramError
from tenderscout.telegram.messages import cut

__all__ = ["PER_ROUND", "REFUSED", "deliver_waiting"]

REFUSED = (401, 404)  # the token is wrong or was revoked


def deliver_waiting(api: TelegramApi, owner_id: int) -> None:
    """With a token that Telegram refuses nothing is lost: the error is raised."""
    ours = Notification.objects.filter(channel=TELEGRAM)
    send_waiting(
        Outbox(
            rows=ours.exclude(template__in=[ALERT, CANCELLED]),
            send=lambda row: str(api.send(owner_id, cut(_text(row)))),
            errors=(TelegramError,),
            refuses_all=lambda error: getattr(error, "status", None) in REFUSED,
        )
    )


def _text(row: Notification) -> str:
    """A failed channel names its tender by number only."""
    text = words(row)
    if row.template not in FAILURES.values():
        return text
    tender = Tender.objects.filter(pk=row.tender_id).first()
    return f"{about(tender)}\n{text}" if tender else text
