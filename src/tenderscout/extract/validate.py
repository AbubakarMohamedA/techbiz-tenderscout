"""Checks each extracted item before it is stored (§10.2 steps 3-4, §13.5).

The snippet must be on the page given (EXACT, or NEAR at fuzzy ≥ 0.9). Chunks often hold two
pages, so the other pages of the quoted chunk are tried too and the page is corrected. An item whose
snippet is nowhere is kept and marked NOT_FOUND (UNVERIFIED): a real requirement is never lost.
Figures are normalised; a figure the snippet does not state makes the item "Needs human check".
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Any

from pydantic import ValidationError

from tenderscout.db.models import DocChunk
from tenderscout.documents.quotes import (
    Match,
    document_words,
    find_quote,
    match_quote,
)
from tenderscout.extract.numbers import UNCONFIRMED, normalise, unconfirmed
from tenderscout.extract.schema import ExtractedItem
from tenderscout.extract.taxonomy import stored_type

NEEDS_CHECK = Decimal("0.59")  # below 0.6: "Needs human check" (§10.5)
TYPE_LABEL = "type_label"
_RANK: Mapping[Match, int] = {"EXACT": 0, "NEAR": 1, "NOT_FOUND": 2}


@dataclass(frozen=True)
class Checked:
    """An item as it is stored: a `requirement` row and its `source_citation`."""

    stage: str
    code: str | None
    requirement_type: str
    text: str
    normalised: dict[str, Any]
    is_pass_fail: bool | None
    max_score: Decimal | None
    lot_no: str
    document_id: int
    page: int
    snippet: str
    confidence: Decimal
    match: Match

    @property
    def verified(self) -> bool:
        return self.match != "NOT_FOUND"

    @property
    def key(self) -> tuple[str, ...]:
        """Two items with this in common are the same requirement read twice."""
        words = " ".join(re.findall(r"\w+", self.snippet.casefold()))
        return (self.stage, self.requirement_type, (self.code or "").casefold(), words)


@dataclass(frozen=True)
class _Place:
    document_id: int
    page_from: int
    page_to: int
    text: str


def places(chunk_ids: Iterable[int]) -> dict[int, _Place]:
    rows = DocChunk.objects.filter(pk__in=list(chunk_ids))
    return {
        pk: _Place(document, first or 1, last or first or 1, text or "")
        for pk, document, first, last, text in rows.values_list(
            "pk", "document_id", "page_from", "page_to", "text"
        )
    }


def check(item: ExtractedItem, sent: Mapping[int, _Place]) -> Checked:
    """`sent`: the chunks Claude was given, by id, in reading order."""
    place = sent.get(item.chunk)
    page, match = (
        _locate(place, item.snippet, item.page) if place else (item.page, "NOT_FOUND")
    )
    if match == "NOT_FOUND":  # a wrong or invented chunk id: the words may be elsewhere
        place = _quoted_in(item.snippet, sent) or place
        if place is not None:
            page, match = _locate(place, item.snippet, item.page)
    if place is None:  # an invented place: no page can be trusted, keep the item
        first = next(iter(sent.values()))
        return _checked(item, first.document_id, item.page, "NOT_FOUND")
    snippet = item.snippet
    if match != "NOT_FOUND":  # store what the page says, not Claude's version of it
        snippet = document_words(place.document_id, snippet, page=page) or snippet
    return _checked(item, place.document_id, page, match, snippet)


def _quoted_in(snippet: str, sent: Mapping[int, _Place]) -> _Place | None:
    """The chunk that holds the snippet, when Claude gave an id it was not sent."""
    ranked: list[tuple[int, int, _Place]] = []
    for index, place in enumerate(sent.values()):
        match = match_quote(place.text, snippet)
        if match != "NOT_FOUND":
            ranked.append((_RANK[match], index, place))
    return min(ranked, key=lambda r: r[:2])[2] if ranked else None


def _locate(place: _Place, snippet: str, page: int) -> tuple[int, Match]:
    pages = range(place.page_from, place.page_to + 1)
    order = sorted(pages, key=lambda p: (p != page, p))
    best: tuple[int, Match] = (page if page in pages else place.page_from, "NOT_FOUND")
    for candidate in order:
        match = find_quote(place.document_id, snippet, page=candidate, sheet=None)
        if match == "EXACT":
            return candidate, match
        if match == "NEAR" and best[1] == "NOT_FOUND":
            best = (candidate, match)
    return best


def _checked(
    item: ExtractedItem,
    document: int,
    page: int,
    match: Match,
    snippet: str | None = None,
) -> Checked:
    """`snippet`: the words stored as the quote, when they are not Claude's."""
    snippet = item.snippet if snippet is None else snippet
    kind, label = stored_type(item.stage, item.requirement_type)
    values = normalise(item.normalised)
    confidence = Decimal(str(round(item.confidence, 3)))
    loose = unconfirmed(values, snippet)
    if loose:
        values[UNCONFIRMED] = loose
        confidence = min(confidence, NEEDS_CHECK)
    if label:
        values[TYPE_LABEL] = label
    return Checked(
        stage=item.stage,
        code=item.code.strip() or None,
        requirement_type=kind,
        text=item.text,
        normalised=values,
        is_pass_fail=item.is_pass_fail,
        max_score=None if item.max_score is None else Decimal(str(item.max_score)),
        lot_no=item.lot_no.strip() or "ALL",
        document_id=document,
        page=page,
        snippet=snippet,
        confidence=confidence,
        match=match,
    )


def check_reviewed(
    document_id: int, requirements: Sequence[Mapping[str, Any]]
) -> list[Checked]:
    """Requirements of a template a person reviewed: their quotes are checked like any other."""
    checked = []
    for data in requirements:
        try:
            item = ExtractedItem.model_validate(
                {
                    "code": "",
                    "normalised": {},
                    "is_pass_fail": True,
                    "max_score": None,
                    "lot_no": "ALL",
                    "confidence": 1.0,
                    "chunk": 0,
                }
                | dict(data)
            )
        except ValidationError:
            continue  # not in the form of an extracted item: nothing to cite
        match = find_quote(document_id, item.snippet, page=item.page, sheet=None)
        checked.append(_checked(item, document_id, item.page, match))
    return checked


def without_doubles(items: Iterable[Checked]) -> list[Checked]:
    """The first of each requirement read twice, verified ones before the others."""
    kept: dict[tuple[str, ...], Checked] = {}
    for item in items:
        held = kept.get(item.key)
        if held is None:
            kept[item.key] = item
        elif not held.verified and item.verified:
            kept[item.key] = replace(item)
    return list(kept.values())
