"""The number check: every number in `normalised` is in the quoted words, or is listed.

Analyses also hold numbers that were calculated or read elsewhere on the page. Those are listed
with their value in `numbers_to_check.json`, for the person who checks the fixture. A number that
is neither quoted nor listed is a problem, so changing any number makes the check fail.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from tenderscout.evaluation.model import Fixture, Requirement

LISTED = "numbers_to_check.json"

type Listed = tuple[str, str, str, Any]  # code, lot, key, value

_NUMBER = re.compile(
    r"(\d[\d,]*(?:\.\d+)?)\s*(million|billion|[mb]n?\b)?", re.IGNORECASE
)
_ISO_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})(?:T[\d:]+(?:[+-][\d:]+|Z)?)?")
_WORDS = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen"
    " fifteen sixteen seventeen eighteen nineteen twenty"
).split()
_TENS = {"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "ninety": 90}
_WORD_VALUES = {word: value for value, word in enumerate(_WORDS)} | _TENS
_SCALES = {"m": 1_000_000, "b": 1_000_000_000}


def to_number(text: str) -> float:
    return float(text.replace(",", ""))


def numbers_in(text: str) -> set[float]:
    """Numbers written as digits, as digits with a scale (5 million) or as words (three)."""
    found: set[float] = set()
    for digits, scale in _NUMBER.findall(text):
        value = to_number(digits)
        found.add(value)
        if scale:
            found.add(value * _SCALES[scale[0].lower()])
    words = re.findall(r"[a-z]+", text.lower())
    return found | {float(_WORD_VALUES[w]) for w in words if w in _WORD_VALUES}


def _is_stated(value: float, stated: set[float]) -> bool:
    if value in stated:
        return True
    return 0 < value < 1 and round(value * 100, 6) in stated  # 0.8 is written as 80%


def _date_is_stated(day: dt.date, text: str, stated: set[float]) -> bool:
    month = day.strftime("%b").lower() in text.lower() or day.month in stated
    # "1st", "2nd": the digits are found, the ending is ignored.
    return month and {float(day.day), float(day.year)} <= stated


def _leaves(value: Any) -> Iterator[Any]:
    if isinstance(value, Mapping):
        for item in value.values():
            yield from _leaves(item)
    elif isinstance(value, list):
        for item in value:
            yield from _leaves(item)
    elif value is not None and not isinstance(value, bool):
        yield value


def unstated(value: Any, snippet: str) -> list[Any]:
    """The numbers and dates inside `value` that the snippet does not state."""
    stated = numbers_in(snippet)
    missing: list[Any] = []
    for leaf in _leaves(value):
        if isinstance(leaf, int | float):
            ok = _is_stated(float(leaf), stated)
        elif date := _ISO_DATE.fullmatch(str(leaf)):
            day = dt.date.fromisoformat(date.group(1))
            ok = _date_is_stated(day, snippet, stated)
        else:
            digits = re.findall(r"\d[\d,]*(?:\.\d+)?", str(leaf))
            ok = all(_is_stated(to_number(d), stated) for d in digits)
        if not ok:
            missing.append(leaf)
    return missing


def unstated_in(requirement: Requirement) -> list[tuple[str, Any]]:
    """(key, number) of the requirement's numbers that its own citation does not state."""
    snippet = requirement.citation.snippet if requirement.citation else ""
    return [
        (key, leaf)
        for key, value in requirement.normalised.items()
        if key not in requirement.computed
        for leaf in unstated(value, snippet)
    ]


def load_accepted(golden: Path) -> dict[str, list[Listed]]:
    data = json.loads((golden / LISTED).read_text(encoding="utf-8"))
    return {
        tid: [(n["code"], n["lot_no"], n["key"], n["value"]) for n in numbers]
        for tid, numbers in data.items()
    }


def check_numbers(
    fixture: Fixture, accepted: Mapping[str, Sequence[Listed]]
) -> list[str]:
    """Numbers without a source that are not listed, and listed ones that are gone."""
    found = Counter(
        (r.code, r.lot_no, key, number)
        for r in fixture.requirements
        for key, number in unstated_in(r)
    )
    listed = Counter(accepted.get(fixture.tid, ()))
    return [
        f"{fixture.tid} {code} (lot {lot}): {key} = {number!r} is not in the cited words"
        for code, lot, key, number in (found - listed).elements()
    ] + [
        f"{fixture.tid} {code} (lot {lot}): {key} = {number!r} is listed in {LISTED}"
        " but no longer in the fixture, or now has a source"
        for code, lot, key, number in (listed - found).elements()
    ]
