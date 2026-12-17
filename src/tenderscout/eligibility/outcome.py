"""What the bot finds when it holds one requirement against what is recorded about us."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from enum import StrEnum


class Status(StrEnum):
    MET = "MET"
    PARTIAL = "PARTIAL"
    NOT_MET = "NOT_MET"
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"


@dataclass(frozen=True)
class Outcome:
    status: Status
    text: str
    key: str | None = None  # the register item it was held against
    project_id: int | None = None
    # Not met, and it cannot be closed before the deadline (a HARD gap, §11.5).
    hard: bool = False
    # Not met: the usual days to get it. None: not known, so it counts as obtainable.
    lead_days: float | None = None
    unanswered: bool = False  # a question to us is open (§15.10.3: NEEDS_REVIEW)


@dataclass(frozen=True)
class Days:
    """The days an answer is held against."""

    today: date
    closing: date  # today when the tender has no closing date
    validity_end: date | None  # the last day of the tender's validity, if known


def to_prepare(text: str) -> Outcome:
    return Outcome(Status.MET, text)


def unknown(text: str) -> Outcome:
    return Outcome(Status.UNKNOWN, text)


_WORST_FIRST = (
    Status.NOT_MET,
    Status.UNKNOWN,
    Status.PARTIAL,
    Status.MET,
    Status.NOT_APPLICABLE,
)


def worst(outcomes: Sequence[Outcome]) -> Outcome:
    """A requirement that asks for several things is as good as the worst of them. Its text says
    all of them, the worst first."""
    ordered = sorted(outcomes, key=_badness)
    texts = dict.fromkeys(one.text for one in ordered)
    return replace(
        ordered[0],
        text=" ".join(texts),
        unanswered=any(one.unanswered for one in outcomes),
    )


def _badness(one: Outcome) -> tuple[int, bool, float, bool]:
    return (
        _WORST_FIRST.index(one.status),
        not one.hard,
        -(one.lead_days or 0),
        not one.unanswered,
    )
