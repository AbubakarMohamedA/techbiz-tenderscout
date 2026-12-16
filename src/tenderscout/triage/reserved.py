"""AGPO reservation from the portal field and the mandatory certificate (§9.7.1 row 1, §11.2).

A mandatory AGPO certificate means the tender is reserved, whatever the method field says. The
basis is stored in `tender.reserved_basis`: FIELD (the portal says so, and the documents agree or
are silent), DE_FACTO (only the documents say so) or CONFLICT (they name different groups). FR-029
reads the group to give the verdict.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

ANY = "AGPO_ANY"
_GROUPS = (
    ("AGPO_YOUTH", re.compile(r"\byouths?\b", re.IGNORECASE)),
    ("AGPO_WOMEN", re.compile(r"\bwom[ae]n\b", re.IGNORECASE)),
    (
        "AGPO_PWD",
        re.compile(r"\bpwds?\b|\bdisabilit(?:y|ies)\b|\bdisabled\b", re.IGNORECASE),
    ),
)
_AGPO = re.compile(
    r"\bagpo\b|access\s+to\s+government\s+procurement\s+opportunit", re.IGNORECASE
)
_OPTIONAL = re.compile(
    r"\b(?:if|where|when)\s+applicable\b|\bif\s+any\b|\bwhere\s+relevant\b|\boptional\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class RequirementLine:
    """One extracted requirement (FR-020), as much of it as the triage reads."""

    stage: str
    requirement_type: str | None
    text: str
    snippet: str | None = None


@dataclass(frozen=True)
class Reservation:
    group: str  # AGPO_YOUTH, AGPO_WOMEN, AGPO_PWD, AGPO_ANY; several joined by commas
    basis: str  # FIELD, DE_FACTO, CONFLICT


def reservation(
    field: bool | None, field_group: str | None, lines: Iterable[RequirementLine]
) -> Reservation | None:
    stated = groups(field_group) or {ANY} if field else set()
    found = _required(lines)
    if not stated and not found:
        return None
    if not found:
        return Reservation(_join(stated), "FIELD")
    specific = found - {ANY} or found
    if len(specific) > 1:
        return Reservation(_join(specific), "CONFLICT")
    if not stated:
        return Reservation(_join(specific), "DE_FACTO")
    if specific == {ANY}:  # the documents name no group: the field's
        specific = stated
    agree = stated == {ANY} or specific <= stated  # the documents may narrow it down
    return Reservation(_join(specific), "FIELD" if agree else "CONFLICT")


def groups(text: str | None) -> set[str]:
    return {code for code, pattern in _GROUPS if text and pattern.search(text)}


def _required(lines: Iterable[RequirementLine]) -> set[str]:
    found: set[str] = set()
    for line in lines:
        words = f"{line.text} {line.snippet or ''}"
        is_agpo = line.requirement_type == "AGPO_CERT" or _AGPO.search(words)
        if line.stage != "MANDATORY" or not is_agpo or _OPTIONAL.search(words):
            continue
        found |= groups(words) or {ANY}
    return found


def _join(codes: set[str]) -> str:
    return ",".join(sorted(codes))
