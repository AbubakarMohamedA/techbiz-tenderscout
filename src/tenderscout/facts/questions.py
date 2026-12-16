"""Conflicts and gaps as short, neutral questions in `open_question` (§7.1, §13.8).

They are for our own team. A person decides whether and how to ask the procuring entity; nothing
here sends anything.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

from tenderscout.db.models import OpenQuestion
from tenderscout.facts.choice import Fact, Groups, different, is_answered, pick
from tenderscout.facts.display import label, lot_prefix, source_text, value_text
from tenderscout.facts.observation import ALL_LOTS, CLOSING, State

CONFLICT = "CONFLICT"
MISSING = "MISSING"
_OURS = (CONFLICT, MISSING)

OPEN = "OPEN"
ASKED = "ASKED"
ANSWERED = "ANSWERED"


@dataclass(frozen=True)
class Question:
    kind: str
    key: str
    text: str


def conflicts(groups: Groups) -> Iterator[tuple[str, str, list[Fact]]]:
    """(key, lot, one fact per different answer) for every fact with more than one answer."""
    for (key, lot), group in sorted(groups.items()):
        answers = different(group)
        if len(answers) > 1:
            yield key, lot, answers


def questions(groups: Groups, *, closing_missing: bool) -> list[Question]:
    """Conflicts first, then gaps. A closing date is asked for even if no source mentions it."""
    found = [
        Question(CONFLICT, key, _which(key, lot, answers))
        for key, lot, answers in conflicts(groups)
    ]
    if closing_missing:
        gaps = [
            f for (key, _), group in groups.items() if key == CLOSING for f in group
        ]
        found.append(Question(MISSING, CLOSING, _what(CLOSING, ALL_LOTS, pick(gaps))))
    found += [
        Question(MISSING, key, _what(key, lot, pick(group)))
        for (key, lot), group in sorted(groups.items())
        if key != CLOSING and not is_answered(groups, key, lot)
    ]
    return found


def _which(key: str, lot: str, answers: list[Fact]) -> str:
    *first, last = [f"{value_text(f)} ({source_text(f)})" for f in answers]
    choices = f"{', '.join(first)} or {last}"
    return f"{lot_prefix(lot)}Which {label(key)} applies: {choices}?"


def _what(key: str, lot: str, gap: Fact | None) -> str:
    name, state = label(key), gap.state if gap else State.NOT_STATED
    where = f" ({source_text(gap)})" if gap else ""
    text = {
        State.TEMPLATE_BLANK: f"The documents leave the {name} blank{where}. What is it?",
        State.DEFERRED_TO_CONTRACT: f"The documents leave the {name} to the contract"
        f"{where}. Can this be stated before the closing date?",
        State.PORTAL_ONLY: f"The documents refer to the notice for the {name}{where}."
        " What is it?",
    }.get(state, f"The documents do not state the {name}. What is it?")
    return lot_prefix(lot) + text


def update_questions(tender_id: int, wanted: list[Question]) -> None:
    """Bring the CONFLICT and MISSING questions of the tender up to date.

    A question that no longer stands becomes ANSWERED, and OPEN again if it returns. One that a
    person marked ASKED or DROPPED stays so while its text is the same."""
    rows = OpenQuestion.objects.filter(
        tender_id=tender_id, kind__in=_OURS, fact_key__isnull=False
    )
    left = list(rows.order_by("id"))
    new: list[Question] = []
    for question in wanted:
        row = next((r for r in left if r.question == question.text), None)
        if row is None:
            new.append(question)
            continue
        left.remove(row)
        if row.status == ANSWERED:
            _set(row, status=OPEN)
    for question in new:
        same = (question.kind, question.key)
        row = next(
            (r for r in left if r.status == OPEN and (r.kind, r.fact_key) == same), None
        )
        if row is None:
            OpenQuestion.objects.create(
                tender_id=tender_id,
                kind=question.kind,
                question=question.text,
                fact_key=question.key,
            )
        else:
            left.remove(row)
            _set(row, question=question.text)
    for row in left:
        if row.status in (OPEN, ASKED):
            _set(row, status=ANSWERED)


def _set(row: OpenQuestion, **values: str) -> None:
    OpenQuestion.objects.filter(pk=row.pk).update(**values)
