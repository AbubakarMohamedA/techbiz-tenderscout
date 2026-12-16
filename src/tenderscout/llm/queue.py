"""The queue of Claude tasks: one `llm_task` row per input, saved before it runs (§5.4.1, ADR 0012).

    tasks = enqueue("EXTRACT", priority=Priority.NIGHTLY, tender_id=7, chunks=[12, 13])

The caller reads `output` of these rows once they are DONE. An input over the limit gives several
rows, whose results the caller merges.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from enum import IntEnum, StrEnum
from typing import Any

from django.conf import settings
from django.db import transaction
from django.db.models import Case, F, Q, QuerySet, Value, When
from django.db.models.functions import Least
from django.utils import timezone

from tenderscout.db.models import LlmTask
from tenderscout.llm.client import estimate_tokens
from tenderscout.llm.kinds import Piece, TaskKind, build_user, get_kind, load_pieces
from tenderscout.llm.splitting import split

MAX_ATTEMPTS = 5
# How long a RUNNING task belongs to its worker: longer than two calls that both time out. After
# that another worker takes it over. A restarted worker does so at once (release_interrupted).
LEASE = timedelta(minutes=30)


class Priority(IntEnum):
    """Lower runs earlier; within one priority the tender that closes soonest (§5.4.1)."""

    NIGHTLY = 1
    UPDATE = 2
    QUESTION = 3
    WEBSITE = 4
    TRAINING = 5


class Status(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    DONE = "DONE"
    FAILED = "FAILED"
    WAITING_LIMIT = "WAITING_LIMIT"


def enqueue(
    kind: str,
    *,
    priority: Priority,
    tender_id: int | None = None,
    chunks: Sequence[int] = (),
    params: Mapping[str, Any] | None = None,
) -> list[LlmTask]:
    """Save the task, or the tasks it is split into, and return their rows. An input that is
    already there is not added again: its row is returned, with the result if it is DONE. A
    FAILED one is tried again. `params` must be plain JSON values."""
    task_kind = get_kind(kind)
    values = dict(params or {})
    pieces = load_pieces(task_kind, [{"id": number} for number in chunks])
    with transaction.atomic():
        return [
            _save(task_kind, priority, tender_id, group, values)
            for group in _groups(task_kind, pieces, values)
        ]


def lookup(
    kind: str,
    *,
    tender_id: int | None = None,
    chunks: Sequence[int] = (),
    params: Mapping[str, Any] | None = None,
) -> list[LlmTask] | None:
    """The rows `enqueue` would return for this input, without saving or retrying anything.
    None when one of them is not there yet."""
    task_kind = get_kind(kind)
    values = dict(params or {})
    pieces = load_pieces(task_kind, [{"id": number} for number in chunks])
    digests = [
        fingerprint(task_kind, tender_id, ref, build_user(task_kind, group, values))
        for group in _groups(task_kind, pieces, values)
        for ref in [{"chunks": [piece.ref for piece in group], "params": values}]
    ]
    found = LlmTask.objects.in_bulk(digests, field_name="input_hash")
    return [found[d] for d in digests] if len(found) == len(set(digests)) else None


def _groups(
    kind: TaskKind, pieces: list[Piece], params: Mapping[str, Any]
) -> list[list[Piece]]:
    room = settings.TENDERSCOUT_ENV.llm.max_input_tokens
    room -= estimate_tokens(kind.full_system)
    room -= estimate_tokens(build_user(kind, [], params))
    return split(pieces, room) or [[]]


def _save(
    kind: TaskKind,
    priority: Priority,
    tender_id: int | None,
    pieces: list[Piece],
    params: dict[str, Any],
) -> LlmTask:
    ref = {"chunks": [piece.ref for piece in pieces], "params": params}  # as in lookup
    digest = fingerprint(kind, tender_id, ref, build_user(kind, pieces, params))
    task, created = LlmTask.objects.get_or_create(
        input_hash=digest,
        defaults={
            "kind": kind.name,
            "tender_id": tender_id,
            "priority": priority,
            "input_ref": ref,
            "model": kind.model_id,
            "status": Status.PENDING,
        },
    )
    if not created:
        _ask_again(task, priority)
    task.refresh_from_db()
    return task


def _ask_again(task: LlmTask, priority: Priority) -> None:
    same = LlmTask.objects.filter(pk=task.pk)
    same.filter(status=Status.FAILED).update(
        status=Status.PENDING, attempts=0, error=None, resume_after=None
    )
    same.exclude(status=Status.DONE).update(priority=Least(F("priority"), priority))


def fingerprint(
    kind: TaskKind, tender_id: int | None, ref: Mapping[str, Any], user: str
) -> str:
    """SHA-256 of everything that decides the answer: tender, references, text, prompt, schema
    and model."""
    parts = [kind.name, kind.model_id, tender_id, ref, kind.full_system, user]
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def unfinished() -> QuerySet[LlmTask]:
    return LlmTask.objects.exclude(status__in=[Status.DONE, Status.FAILED])


def ready(now: datetime) -> QuerySet[LlmTask]:
    """The tasks that can run when the queue is not paused, in the order in which they run:
    interrupted ones, then by priority, then the tender that closes soonest."""
    due = Q(status=Status.PENDING) & (Q(resume_after=None) | Q(resume_after__lte=now))
    abandoned = Q(status=Status.RUNNING, resume_after__lte=now)
    interrupted = Case(When(status=Status.PENDING, then=Value(1)), default=Value(0))
    return LlmTask.objects.filter(
        Q(status=Status.WAITING_LIMIT) | due | abandoned
    ).order_by(
        interrupted,
        F("priority").asc(nulls_last=True),
        F("tender__closing_at").asc(nulls_last=True),
        "id",
    )


def claim(tasks: QuerySet[LlmTask], now: datetime) -> LlmTask | None:
    """Take the first of `tasks` for this worker. `resume_after` is then the end of its lease,
    and shows later whether the task still belongs to this worker."""
    with transaction.atomic():
        task = tasks.select_for_update(skip_locked=True, of=("self",)).first()
        if task is None:
            return None
        task.status = Status.RUNNING
        task.resume_after = now + LEASE
        task.attempts = (task.attempts or 0) + 1
        task.save(update_fields=["status", "resume_after", "attempts"])
        return task


def settle(task: LlmTask, status: Status, **values: Any) -> bool:
    """End this worker's turn with the task. False, and nothing is saved, when its lease ran out
    and another worker took it over."""
    mine = LlmTask.objects.filter(
        pk=task.pk, status=Status.RUNNING, resume_after=task.resume_after
    )
    if status in (Status.DONE, Status.FAILED):
        values["finished_at"] = timezone.now()
    return bool(mine.update(**({"resume_after": None} | values | {"status": status})))


def release_interrupted() -> int:
    """End the lease of every RUNNING task, so that they run first. For the start of the LLM
    worker service, of which there is one (§18.1): what is RUNNING then was cut off."""
    return LlmTask.objects.filter(status=Status.RUNNING).update(
        resume_after=timezone.now()
    )
