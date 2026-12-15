"""Pairs the expected requirements of a tender with the ones the bot found.

Two items are the same when stage, type and thresholds agree, whatever the wording. The same
stage and type with another threshold is a wrong threshold: it is reported apart and does not
count as found. Code, lot and wording only choose between several candidates, except for the
general OTHER_ types, where they must show that both are about the same thing.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from tenderscout.evaluation.model import Requirement
from tenderscout.evaluation.normalise import thresholds

# Share of the shorter text's words that two OTHER_ items must have in common.
SAME_SUBJECT = 0.5

type Pair = tuple[Requirement, Requirement]


@dataclass(frozen=True)
class MatchResult:
    matched: tuple[Pair, ...]
    wrong_threshold: tuple[Pair, ...]
    missed: tuple[Requirement, ...]
    extra: tuple[Requirement, ...]


@dataclass(frozen=True, order=True)
class _Candidate:
    """Ordered from worst to best pair."""

    right_threshold: bool
    same_code: bool
    thresholds_agreed: int
    same_lot: bool
    similarity: float
    expected: int  # negative index, so that ties go to the first item
    found: int


def match_requirements(
    expected: Sequence[Requirement], found: Sequence[Requirement]
) -> MatchResult:
    """One found item answers at most one expected item; the best pairs are taken first."""
    candidates = [
        candidate
        for i, e in enumerate(expected)
        for j, f in enumerate(found)
        if (candidate := _candidate(i, e, j, f)) is not None
    ]
    pairs: dict[int, tuple[int, bool]] = {}
    used: set[int] = set()
    for c in sorted(candidates, reverse=True):
        i, j = -c.expected, -c.found
        if i not in pairs and j not in used:
            pairs[i] = (j, c.right_threshold)
            used.add(j)
    chosen = sorted(pairs.items())
    return MatchResult(
        matched=tuple((expected[i], found[j]) for i, (j, ok) in chosen if ok),
        wrong_threshold=tuple(
            (expected[i], found[j]) for i, (j, ok) in chosen if not ok
        ),
        missed=tuple(e for i, e in enumerate(expected) if i not in pairs),
        extra=tuple(f for j, f in enumerate(found) if j not in used),
    )


def _candidate(i: int, e: Requirement, j: int, f: Requirement) -> _Candidate | None:
    if (e.stage, e.requirement_type) != (f.stage, f.requirement_type):
        return None
    same_code = bool(e.code) and e.code.casefold() == f.code.casefold()
    similarity = _similarity(e.text, f.text)
    general = e.requirement_type.startswith("OTHER_")
    if general and not same_code and similarity < SAME_SUBJECT:
        return None
    agreed, wanted = _agreement(e, f)
    return _Candidate(
        right_threshold=agreed == wanted,
        same_code=same_code,
        thresholds_agreed=agreed,
        same_lot=e.lot_no == f.lot_no,
        similarity=similarity,
        expected=-i,
        found=-j,
    )


def _agreement(e: Requirement, f: Requirement) -> tuple[int, int]:
    """(thresholds of the expected item that the found item states too, all of them)."""
    wanted, stated = thresholds(e.normalised), thresholds(f.normalised)
    agreed = sum(
        bool(values & stated.get(name, frozenset())) for name, values in wanted.items()
    )
    return agreed, len(wanted)


def _similarity(a: str, b: str) -> float:
    first, second = (
        {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2}  # noqa: PLR2004
        for text in (a, b)
    )
    shorter = min(len(first), len(second))
    return len(first & second) / shorter if shorter else 0.0
