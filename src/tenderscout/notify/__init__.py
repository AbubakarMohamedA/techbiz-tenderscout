"""What the team is told by e-mail (§14.4, §14.5; FR-032, ADR 0038).

`send_tender_email(tender_id)` sends one complete e-mail about a tender to everybody who receives
its verdict, a reply in the same thread when it changed, and a short one when it was cancelled.
`send_digest()` sends one line for each tender with nothing to build. Both may be called again: the
same e-mail never goes to the same person twice. `could_not_prepare` tells the owner of an e-mail
that could not be made.
"""

from __future__ import annotations

from tenderscout.notify.delivery import CHANNEL, MAX_ATTEMPTS, Sent, alert
from tenderscout.notify.digest import send_digest
from tenderscout.notify.tender_email import send_tender_email
from tenderscout.packs.bundle import pack_version

__all__ = [
    "MAX_ATTEMPTS",
    "Sent",
    "could_not_prepare",
    "send_digest",
    "send_tender_email",
]


def could_not_prepare(tender_id: int, error: Exception, channel: str = CHANNEL) -> None:
    """The kind of error only: its words may quote a document."""
    kind = type(error).__name__
    what = "e-mail" if channel == CHANNEL else "alert on Telegram"
    text = f"The {what} about tender {tender_id} could not be made ({kind})."
    alert(tender_id, text, channel, pack_version=pack_version(tender_id))
