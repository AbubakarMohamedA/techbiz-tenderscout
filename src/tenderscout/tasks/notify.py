"""Messages to the team: the e-mail (§14.5) and the Telegram alert (§14.3) about each tender, and the
scheduled ones (§8.1). The reminders are a placeholder: later FRs build them."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from celery import shared_task

from common.logging import log_event
from tenderscout.board import send_board
from tenderscout.notify import (
    MAX_ATTEMPTS,
    Sent,
    could_not_prepare,
    send_digest,
    send_tender_email,
)
from tenderscout.notify.delivery import CHANNEL, TELEGRAM
from tenderscout.telegram.alert import send_tender_alert

logger = logging.getLogger("tenderscout.tasks")
BACK_OFF_S = (60, 5 * 60, 30 * 60)  # before each of the three retries (§14.4)


@shared_task(name="notify.tender_email", bind=True, max_retries=MAX_ATTEMPTS - 1)
def tender_email(self: Any, tender_id: int) -> None:
    """Send it when the tender's pipeline has finished (FR-042 asks for it)."""
    _send(self, tender_id, send_tender_email, CHANNEL)


@shared_task(name="notify.tender_telegram", bind=True, max_retries=MAX_ATTEMPTS - 1)
def tender_telegram(self: Any, tender_id: int) -> None:
    """The same on Telegram. A job of its own, so one channel never waits for the other (§14.4)."""
    _send(self, tender_id, send_tender_alert, TELEGRAM)


def _send(task: Any, tender_id: int, send: Callable[[int], Sent], channel: str) -> None:
    tries = task.request.retries
    wait = BACK_OFF_S[min(tries, len(BACK_OFF_S) - 1)]
    try:
        result = send(tender_id)
    except Exception as error:
        if tries >= task.max_retries:
            could_not_prepare(tender_id, error, channel)
            raise
        raise task.retry(exc=error, countdown=wait) from error
    if result is Sent.AGAIN:
        raise task.retry(countdown=wait)


@shared_task(name="notify.deadline_board")
def deadline_board() -> None:
    """Beat sends this every five minutes; the board goes once a night (§14.7). What failed is
    tried again at the next look."""
    send_board()


@shared_task(name="notify.reminders")
def reminders() -> None:
    """Closing and event reminders (§14.8)."""
    log_event(logger, "task.not_built", code="FR-045, FR-057")


@shared_task(name="notify.weekly_digest")
def weekly_digest() -> None:
    """Weekly digest: the tenders with nothing to build. Pipeline, deadlines and market statistics
    (§8.1) have no FR yet. What fails is in the next one."""
    send_digest()
