"""Why no task can run now, and until when (§5.4.1): usage and rate limits, budgets and pacing.

The pause is not a switch that could be left on. It follows from the tasks that are waiting and
from what was spent, so it ends by itself at the reset time, when a budget is raised, or when
LLM_AUTH_MODE changes.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from django.conf import settings
from django.db.models import Max, Q, QuerySet, Sum
from django.utils import timezone

from common.config_types import LlmConfig
from tenderscout.db.models import LlmTask
from tenderscout.llm.errors import ClaudePaused, PauseReason
from tenderscout.llm.queue import Priority, Status
from tenderscout.scheduling.locks import queue_redis

# The limits of each mode. A budget is not here: it is worked out again every time.
LIMITS = {
    "subscription": (
        PauseReason.USAGE_LIMIT,
        PauseReason.SPEND_LIMIT,
        PauseReason.ACCESS,
    ),
    "api_key": (PauseReason.RATE_LIMIT, PauseReason.SPEND_LIMIT, PauseReason.ACCESS),
}
WINDOW = timedelta(hours=5)  # the subscription's rolling window (§5.4.1)
SPACING_KEY = "tenderscout:llm:spacing"


@dataclass(frozen=True)
class Pause:
    reason: PauseReason
    until: datetime
    stated: bool = True  # False: our own guess, as Claude gave no time


def _config() -> LlmConfig:
    config: LlmConfig = settings.TENDERSCOUT_ENV.llm
    return config


def pause_of(error: ClaudePaused) -> Pause:
    if error.resume_at is not None:
        return Pause(error.reason, error.resume_at)
    retry = timedelta(minutes=_config().limit_retry_minutes)
    return Pause(error.reason, timezone.now() + retry, stated=False)


def waiting_error(mode: str, reason: PauseReason) -> str:
    """`llm_task.error` of a waiting task. SPEND_LIMIT and ACCESS exist in both modes, for a
    different account in each, so those carry the mode."""
    shared = reason in (PauseReason.SPEND_LIMIT, PauseReason.ACCESS)
    return f"{reason}:{mode}" if shared else reason.value


def limited_until(now: datetime) -> datetime | None:
    """The end of the limit that some worker ran into, if it is still to come."""
    mode = _config().auth_mode
    latest: datetime | None = LlmTask.objects.filter(
        status=Status.WAITING_LIMIT,
        error__in=[waiting_error(mode, reason) for reason in LIMITS[mode]],
        resume_after__gt=now,
    ).aggregate(latest=Max("resume_after"))["latest"]
    return latest


def budget_stop(now: datetime) -> Pause | None:
    """Only in API mode: the subscription is not paid by use."""
    config = _config()
    if config.auth_mode != "api_key":
        return None
    today = timezone.localtime(now).replace(hour=0, minute=0, second=0, microsecond=0)
    month = today.replace(day=1)
    if _spent_since(month) >= Decimal(str(config.monthly_budget_usd)):
        next_month = (month + timedelta(days=32)).replace(day=1)
        return Pause(PauseReason.MONTHLY_BUDGET, next_month)
    if _spent_since(today) >= Decimal(str(config.daily_budget_usd)):
        return Pause(PauseReason.DAILY_BUDGET, today + timedelta(days=1))
    return None


def _spent_since(start: datetime) -> Decimal:
    """What failed calls of unfinished tasks cost counts too, whenever it was spent."""
    spent: Decimal | None = LlmTask.objects.filter(
        Q(finished_at__gte=start) | Q(finished_at=None)
    ).aggregate(spent=Sum("cost_usd"))["spent"]
    return spent or Decimal(0)


def within_window_cap(tasks: QuerySet[LlmTask], now: datetime) -> QuerySet[LlmTask]:
    """Training waits once LLM_MAX_TASKS_PER_WINDOW tasks ran in the last 5 hours. The rest does
    not: the cap is there to keep capacity for it."""
    cap = _config().max_tasks_per_window
    if not cap:
        return tasks
    recent = LlmTask.objects.filter(
        Q(finished_at__gt=now - WINDOW) | Q(status=Status.RUNNING)
    )
    if recent.count() < cap:
        return tasks
    return tasks.filter(priority__lt=Priority.TRAINING)


def take_turn() -> bool:
    """LLM_MIN_SECONDS_BETWEEN_TASKS over all workers: one start per interval."""
    gap_ms = round(_config().min_seconds_between_tasks * 1000)
    return not gap_ms or bool(queue_redis().set(SPACING_KEY, 1, px=gap_ms, nx=True))


def seconds_to_next_turn() -> float:
    if not _config().min_seconds_between_tasks:
        return 0
    return max(0, int(queue_redis().pttl(SPACING_KEY))) / 1000
