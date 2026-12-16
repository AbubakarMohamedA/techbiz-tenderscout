"""The order of the passes (§10.2): extraction, missed-items check, validation, saving."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from tenderscout.db.models import LlmTask
from tenderscout.extract.gather import Gathered, gather
from tenderscout.extract.prompts import EXTRACT, MISSED_ITEMS
from tenderscout.extract.schema import ExtractedItem, Extraction
from tenderscout.extract.store import is_verified, save_requirements
from tenderscout.extract.validate import check, check_reviewed, places, without_doubles
from tenderscout.llm.queue import Priority, Status, enqueue, lookup

type State = Literal["WAITING", "FAILED", "DONE"]

NO_DOCUMENTS = "no processed document to read"
MISSED_CHECK_FAILED = "the missed-items pass failed; its check is missing"


@dataclass
class Progress:
    state: State
    saved: int = 0
    notes: list[str] = field(default_factory=list)


def advance(
    tender_id: int, *, priority: Priority = Priority.NIGHTLY, retry: bool = False
) -> Progress:
    """`retry`: ask again what failed before. Otherwise a failed pass stays FAILED."""
    found = gather(tender_id)
    if not found.chunks and not found.reviewed:
        return Progress("DONE", notes=[NO_DOCUMENTS])
    ask = _Asker(tender_id, priority, retry)
    tasks = ask(EXTRACT, found.chunks, {}) if found.chunks else []
    state = _state(tasks)
    if state != "DONE":
        return Progress(state)
    items = _answers(tasks)
    notes: list[str] = []
    missed = _missed_pass(ask, found, items)
    if missed is None:
        return Progress("WAITING")
    if missed.state == "FAILED":
        notes.append(MISSED_CHECK_FAILED)
    tasks += missed.tasks
    sent = places(found.chunks)
    checked = [check(item, sent) for item in [*items, *missed.items]]
    for reviewed in found.reviewed:
        checked += check_reviewed(reviewed.document_id, reviewed.requirements)
    kept = without_doubles(checked)
    save_requirements(tender_id, kept, notes=notes, tasks=[t.pk for t in tasks])
    return Progress("DONE", saved=len(kept), notes=notes)


@dataclass
class _Missed:
    state: State
    tasks: list[LlmTask]
    items: list[ExtractedItem]


@dataclass(frozen=True)
class _Asker:
    tender_id: int
    priority: Priority
    retry: bool

    def __call__(
        self, kind: str, chunks: Sequence[int], params: dict[str, Any]
    ) -> list[LlmTask]:
        """The queue's rows for this input. Asking again would retry a failed one."""
        known = lookup(kind, tender_id=self.tender_id, chunks=chunks, params=params)
        if known and _state(known) == "FAILED" and not self.retry:
            return known
        return enqueue(
            kind,
            priority=self.priority,
            tender_id=self.tender_id,
            chunks=chunks,
            params=params,
        )


def _missed_pass(
    ask: _Asker, found: Gathered, items: Sequence[ExtractedItem]
) -> _Missed | None:
    """None while it waits. Without an evaluation section there is nothing to go through."""
    if not found.evaluation:
        return _Missed("DONE", [], [])
    summary = [f"{i.code} {i.requirement_type}: {i.text[:100]}".strip() for i in items]
    tasks = ask(MISSED_ITEMS, found.evaluation, {"found": summary})
    state = _state(tasks)
    if state == "WAITING":
        return None
    return _Missed(state, tasks, _answers(tasks) if state == "DONE" else [])


def _state(tasks: Sequence[LlmTask]) -> State:
    if any(t.status == Status.FAILED for t in tasks):
        return "FAILED"
    if all(t.status == Status.DONE for t in tasks):
        return "DONE"
    return "WAITING"


def _answers(tasks: Sequence[LlmTask]) -> list[ExtractedItem]:
    return [
        item
        for task in tasks
        for item in Extraction.model_validate(task.output).requirements
    ]


__all__ = ["Progress", "advance", "is_verified"]
