"""Runs the queued tasks one by one (§5.4.1): one fresh call per task, and its result is saved
before the next task starts. Several workers can do this at the same time."""

from __future__ import annotations

import logging
import time
from collections.abc import Mapping
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.db.models import QuerySet
from django.utils import timezone

from common.logging import log_event
from tenderscout.db.models import LlmTask
from tenderscout.llm import alerts, factory, limits
from tenderscout.llm.client import LLMClient, Usage
from tenderscout.llm.errors import ClaudePaused, LlmError, Unavailable
from tenderscout.llm.kinds import TaskKind, build_user, get_kind, load_pieces
from tenderscout.llm.limits import Pause
from tenderscout.llm.queue import (
    MAX_ATTEMPTS,
    Status,
    claim,
    fingerprint,
    ready,
    settle,
    unfinished,
)

# 5, 10, 20 and 40 minutes after the failed attempts of a passing fault.
BACK_OFF = timedelta(minutes=5)
# A Celery job looks for new work no longer than this; Beat starts the next one within a minute.
DRAIN_S = 10 * 60

logger = logging.getLogger("tenderscout.llm")


def drain(max_seconds: float = DRAIN_S) -> int:
    """Run tasks until none is ready, the queue is paused or the time is up. Returns how many."""
    end, count = time.monotonic() + max_seconds, 0
    while time.monotonic() < end:
        if run_next():
            count += 1
            continue
        wait = limits.seconds_to_next_turn()
        if not wait or time.monotonic() + wait > end:
            break
        time.sleep(wait)
    return count


def run_next() -> bool:
    """Run one task. False when there is none to run now."""
    if settings.TENDERSCOUT_ENV.llm.production_mode == "off":
        return False
    now = timezone.now()
    if limits.limited_until(now):
        return False
    tasks = limits.within_window_cap(ready(now), now)
    if not tasks.exists():
        return False
    stop = limits.budget_stop(now)
    if stop is not None:
        _refuse(tasks, now, stop)
        return False
    task = claim(tasks, now) if limits.take_turn() else None
    if task is None:
        return False
    _run(task)
    return True


def _refuse(tasks: QuerySet[LlmTask], now: datetime, stop: Pause) -> None:
    """The call is not made. The next task waits, which tells the owner once."""
    task = claim(tasks, now)
    if task is not None:
        _wait(task, stop, {})


class _Meter:
    """Adds up what the calls of one task used, also of calls whose answer was no good."""

    def __init__(self, task: LlmTask) -> None:
        self._in, self._out = task.tokens_in or 0, task.tokens_out or 0
        self._cost = task.cost_usd or Decimal(0)

    def add(self, usage: Usage) -> None:
        self._in += usage.tokens_in
        self._out += usage.tokens_out
        self._cost += usage.cost_usd

    @property
    def columns(self) -> dict[str, Any]:
        return {
            "tokens_in": self._in,
            "tokens_out": self._out,
            "cost_usd": self._cost,
        }


def _run(task: LlmTask) -> None:
    meter = _Meter(task)
    try:
        if task.attempts > MAX_ATTEMPTS:
            raise LlmError(f"given up after {MAX_ATTEMPTS} attempts without an answer")
        output = _answer(task, factory.make_client(meter.add))
    except ClaudePaused as error:
        _wait(task, limits.pause_of(error), meter.columns)
    except Unavailable as error:
        _try_later(task, error, meter.columns)
    except LlmError as error:
        _fail(task, f"{type(error).__name__}: {error}", meter.columns)
    except Exception as error:  # a fault in a kind must not stop the queue
        log_event(
            logger, "llm.task_error", level=logging.ERROR, exc=error, task=task.kind
        )
        # The class only: a message may hold text of a document.
        _fail(task, type(error).__name__, meter.columns)
    else:
        remaining = unfinished().count()  # this one included: it waited too
        if settle(task, Status.DONE, output=output, error=None, **meter.columns):
            alerts.resumed(remaining)


def _answer(task: LlmTask, client: LLMClient) -> Any:
    kind = get_kind(task.kind)
    ref: Mapping[str, Any] = task.input_ref or {}
    pieces = load_pieces(kind, ref.get("chunks", []))
    user = build_user(kind, pieces, ref.get("params", {}))
    _keep_fingerprint(task, kind, user)
    model = kind.model_id
    if kind.schema is None:
        return {"text": client.complete_text(kind.name, kind.system, user, model)}
    answer = client.complete_json(kind.name, kind.system, user, kind.schema, model)
    return answer.model_dump(mode="json")


def _keep_fingerprint(task: LlmTask, kind: TaskKind, user: str) -> None:
    """The text, the prompt or the model may have changed while the task waited. What is sent is
    the input as it is now, so the result is saved under that input."""
    digest = fingerprint(kind, task.tender_id, task.input_ref or {}, user)
    if digest == task.input_hash:
        return
    same = LlmTask.objects.filter(input_hash=digest).first()
    if same is not None:
        raise LlmError(f"the input changed and is now that of task {same.pk}")
    LlmTask.objects.filter(pk=task.pk).update(input_hash=digest, model=kind.model_id)


def _wait(task: LlmTask, pause: Pause, columns: dict[str, Any]) -> None:
    """A limit is not the task's fault, so it does not count as an attempt."""
    mode = settings.TENDERSCOUT_ENV.llm.auth_mode
    settle(
        task,
        Status.WAITING_LIMIT,
        resume_after=pause.until,
        error=limits.waiting_error(mode, pause.reason),
        attempts=task.attempts - 1,
        **columns,
    )
    log_event(logger, "llm.paused", level=logging.WARNING, reason=pause.reason.value)
    alerts.paused(pause)


def _try_later(task: LlmTask, error: Unavailable, columns: dict[str, Any]) -> None:
    log_event(logger, "llm.unavailable", level=logging.WARNING, reason=str(error))
    if task.attempts >= MAX_ATTEMPTS:
        _fail(task, f"given up after {MAX_ATTEMPTS} attempts: {error}", columns)
        return
    delay = BACK_OFF * 2 ** (task.attempts - 1)
    settle(
        task,
        Status.PENDING,
        resume_after=timezone.now() + delay,
        error=str(error),
        **columns,
    )


def _fail(task: LlmTask, reason: str, columns: dict[str, Any]) -> None:
    log_event(logger, "llm.failed", level=logging.ERROR, task=task.kind, reason=reason)
    settle(task, Status.FAILED, error=reason, **columns)
