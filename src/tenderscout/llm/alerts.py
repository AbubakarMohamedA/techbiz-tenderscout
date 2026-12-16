"""What the owner is told about pauses (§5.4.1, §17.2): once when work stops, once when it goes on.

The messages are rows in `notification` with status PENDING. The Telegram bot (FR-043) and the
alert e-mail (FR-047) send them; until then they wait there. The last row also tells whether the
owner knows about the current pause, so several workers and later looks do not repeat it.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import Any

from django.conf import settings
from django.utils import timezone

from tenderscout.db.models import Notification
from tenderscout.llm.errors import PauseReason
from tenderscout.llm.limits import Pause
from tenderscout.llm.queue import unfinished
from tenderscout.scheduling.locks import queue_redis

PAUSED, RESUMED = "llm_paused", "llm_resumed"
MUCH_LATER = timedelta(hours=1)
LONG_PAUSE = timedelta(days=1)

_WHAT = {
    PauseReason.USAGE_LIMIT: "Claude usage limit reached",
    PauseReason.RATE_LIMIT: "Claude API rate limit reached",
    PauseReason.SPEND_LIMIT: "Claude spend limit reached or no credit left",
    PauseReason.ACCESS: "Claude could not be used: credential refused or CLI missing,",
}


def paused(pause: Pause) -> None:
    with _one_at_a_time():
        last = _last()
        if last and last.template == PAUSED and not _is_news(last.payload, pause):
            return
        _write(
            PAUSED,
            _paused_text(pause),
            reason=pause.reason.value,
            resume_at=pause.until.isoformat() if pause.stated else None,
        )


def resumed(remaining: int) -> None:
    """After the first answer that follows a pause."""
    if not _is_open():  # the usual case, without the lock
        return
    with _one_at_a_time():
        if _is_open():
            _write(RESUMED, f"Resumed at {_clock()}: {_tasks(remaining)} remaining.")


def _is_open() -> bool:
    last = _last()
    return last is not None and last.template == PAUSED


def _last() -> Notification | None:
    ours = Notification.objects.filter(template__in=[PAUSED, RESUMED])
    return ours.order_by("-id").first()


def _is_news(told: dict[str, Any], pause: Pause) -> bool:
    if told["reason"] != pause.reason:
        return True
    if not pause.stated:
        return False
    before = told["resume_at"]
    return not before or pause.until - datetime.fromisoformat(before) > MUCH_LATER


@contextmanager
def _one_at_a_time() -> Iterator[None]:
    with queue_redis().lock("tenderscout:llm:alert", timeout=30, blocking_timeout=30):
        yield


def _write(template: str, text: str, **payload: Any) -> None:
    Notification.objects.create(
        channel="telegram",
        template=template,
        payload={"text": text} | payload,
        status="PENDING",
    )


def _paused_text(pause: Pause) -> str:
    llm = settings.TENDERSCOUT_ENV.llm
    parts = [
        f"{_what(pause.reason)} at {_clock()}.",
        f"{_tasks(unfinished().count())} waiting.",
    ]
    if pause.stated:
        parts.append(f"Expected to resume about {_when(pause.until)}.")
    else:
        parts.append(
            f"No reset time was given: trying every {llm.limit_retry_minutes} minutes."
        )
    if (
        pause.reason is PauseReason.USAGE_LIMIT
        and pause.until - timezone.now() > LONG_PAUSE
    ):
        parts.append("To go on sooner, switch to the API key (LLM_AUTH_MODE=api_key).")
    return " ".join(parts)


def _what(reason: PauseReason) -> str:
    llm = settings.TENDERSCOUT_ENV.llm
    if reason is PauseReason.DAILY_BUDGET:
        usd = f"{llm.daily_budget_usd:g}"
        return f"Claude daily budget of USD {usd} (LLM_DAILY_BUDGET_USD) reached"
    if reason is PauseReason.MONTHLY_BUDGET:
        usd = f"{llm.monthly_budget_usd:g}"
        return f"Claude monthly budget of USD {usd} (LLM_MONTHLY_BUDGET_USD) reached"
    return _WHAT[reason]


def _tasks(count: int) -> str:
    return f"{count} task" if count == 1 else f"{count} tasks"


def _clock() -> str:
    return f"{timezone.localtime():%H:%M}"


def _when(moment: datetime) -> str:
    """`06:40`, or `00:01 on Thu 7 Jan` when it is not today."""
    local = timezone.localtime(moment)
    if local.date() == timezone.localtime().date():
        return f"{local:%H:%M}"
    return f"{local:%H:%M on %a} {local.day} {local:%b}"
