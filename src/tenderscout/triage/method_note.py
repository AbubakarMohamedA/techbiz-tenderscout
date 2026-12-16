"""A low-priority "confirm the method" note when the documents name different methods.

FR-021 picks one method and says when the documents overrule the portal (ADR 0024). Here the
documents disagree among themselves: an e-GP cover says "Direct Procurement" while the invitation
says "open tender" (T14). The method's name and open-tender wording are compared, including PPRA's
"open competitive method", which FR-021 does not read because it is template wording: as a reason to
check, it is worth showing. Wording that says more than the name (framework, EOI, two-stage) adds to
a method rather than contradicting it, and is left out.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from django.conf import settings

from tenderscout.facts.sources import NAMES
from tenderscout.methods import Passage
from tenderscout.methods.cues import Tier, find_cues, is_read


class Priority(StrEnum):
    LOW = "LOW"


@dataclass(frozen=True)
class Reading:
    code: str
    quote: str
    place: str  # "e-GP cover page, page 1"


@dataclass(frozen=True)
class Note:
    text: str
    priority: Priority
    readings: tuple[Reading, ...] = ()


DISAGREE = 2  # readings: two methods named
_OPEN = re.compile(
    r"\bopen\s+competitive\s+(?:tender(?:ing)?\s+)?method\b", re.IGNORECASE
)


def method_note(passages: Iterable[Passage]) -> Note | None:
    readings: dict[str, Reading] = {}
    for passage in passages:
        for code, quote in _named(passage):
            readings.setdefault(code, Reading(code, quote, _place(passage)))
    others = set(readings) - {"OPEN"}
    if others and others <= _advertised():
        # An openly advertised RFP or framework is an open tender too: no disagreement.
        readings.pop("OPEN", None)
    if len(readings) < DISAGREE:
        return None
    said = "; ".join(
        f'the {r.place} says "{r.quote}" ({r.code})' for r in readings.values()
    )
    return Note(f"Confirm the method: {said}.", Priority.LOW, tuple(readings.values()))


def _named(passage: Passage) -> list[tuple[str, str]]:
    found = [(c.code, c.quote) for c in find_cues(passage) if c.tier >= Tier.NAMED]
    match = _OPEN.search(passage.text) if is_read(passage) else None
    if match:
        found.append(("OPEN", " ".join(match.group(0).split())))
    return found


def _advertised() -> set[str]:
    """Methods anyone may answer (config/methods.yaml): not invitation-only, not direct."""
    methods = settings.TENDERSCOUT_CONFIG.methods.methods
    return {
        code
        for code, method in methods.items()
        if not method.invitation_only and method.handling != "LOG_ONLY"
    }


def _place(passage: Passage) -> str:
    return NAMES[passage.source] + (f", page {passage.page}" if passage.page else "")
