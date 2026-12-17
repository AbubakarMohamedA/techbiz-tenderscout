"""The points a tender publishes for one criterion (§11.9.1): steps ("10+ years = 5, 5-9 = 3") or so
many for each project. They come from `evaluation_criterion.bands`, or else from the criterion's own
words, as e-GP's workbook has them only there (ADR 0017).

A scale is used only when all of it is understood. Anything else is None, and a person marks it.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Any


class Unit(StrEnum):
    YEARS = "YEARS"
    COUNT = "COUNT"  # projects, letters, certificates, reports
    DAYS = "DAYS"
    GRADE = "GRADE"
    KES = "KES"


_WHOLE = (Unit.YEARS, Unit.COUNT, Unit.DAYS)  # 9.5 years is in "5-9 years"
COUNTED = (
    r"(?:projects?|assignments?|contracts?|sites?|institutions?|clients?|references?"
    r"|letters?|certificates?|reports?|implementations?|evidence)"
)
_UNITS = {
    Unit.YEARS: re.compile(r"\b(?:years?|yrs?)\b"),
    Unit.DAYS: re.compile(r"\b(?:days?)\b"),
    Unit.GRADE: re.compile(r"\bgrade\b"),
    Unit.KES: re.compile(r"\b(?:kes|kshs?)\b"),
    Unit.COUNT: re.compile(rf"\b{COUNTED}\b"),
}
_NUMBER = r"\d[\d,]*(?:\.\d+)?"
_SCALES = {"thousand": 10**3, "k": 10**3, "million": 10**6, "m": 10**6, "bn": 10**9}
_OR_MORE = r"(?:\+|(?:or|and)\s(?:more|above|over)\b)"
_CONDITION = rf"""
    (?:(?P<over>over|more\ than|above|greater\ than|exceeding|>(?!=))
      |(?P<from>at\ least|minimum(?:\ of)?|not\ less\ than|>=|≥)
      |(?P<under>less\ than|fewer\ than|below|under|<))?\s*
    (?P<before>(?:icta\s+)?grade|(?:kes|kshs?)\b\.?)?\s*
    (?P<low>{_NUMBER})(?:\s*(?P<scale>thousand|million|bn|k|m)\b)?\s*
    (?P<more>{_OR_MORE})?
    (?:\s*(?:-|to\b)\s*(?P<high>{_NUMBER}))?\s*
    (?:(?:similar|comparable|relevant|completed)\s+)*
    (?P<after>years?\b|yrs?\b|days?\b|{COUNTED}\b)?\s*
    (?P<more_after>{_OR_MORE})?
    (?:\s*(?:of\ )?experience\b)?
"""
_WHOLE_CONDITION = re.compile(_CONDITION, re.VERBOSE)
_CONDITION_BEFORE = re.compile(
    rf"(?<![\w.,>=≥<-]){_CONDITION}\s*[-:=(]*\s*$", re.VERBOSE
)
_OTHER_LIMIT = re.compile(
    r"\b(up to|not more than|at most|maximum|max|within|last|past|next)[\s(]*$"
)
_NONE = re.compile(rf"none|nil|zero|no(?: \w+)? {COUNTED}")
_EACH = re.compile(rf"(?:for )?(?:each|every|per) (?:\w+ )?{COUNTED}")
_MARKS = re.compile(
    rf"(?<![\d.,])(?P<marks>{_NUMBER})\s*(?:marks?|mks?|points?|pts?)\b"
)
_FOR_EACH = re.compile(r"\s*(?:for )?(?:each|every|per)\b")
_FOR_EACH_COUNTED = re.compile(
    rf"\s*(?:for )?(?:each|every|per) (?:\w+ ){{0,3}}?{COUNTED}\b"
)
_EACH_ALONE = re.compile(r"\s*each\b(?! \w)")
_EACH_BEFORE = re.compile(rf"\beach (?:\w+ ){{0,2}}?{COUNTED}\s*(?:is|[-:=])?\s*$")
_COUNTED_BEFORE = re.compile(rf"\b{COUNTED}[\s(:,-]*$")
_FEWEST_STEPS = 2  # in prose one step is what is left of a table


@dataclass(frozen=True)
class Step:
    marks: Decimal
    low: Decimal | None = None
    high: Decimal | None = None
    above: bool = False  # more than `low`, not `low` itself
    below: bool = False  # less than `high`, not `high` itself

    def holds(self, value: Decimal, *, whole: bool) -> bool:
        if self.low is not None and (
            value <= self.low if self.above else value < self.low
        ):
            return False
        if self.high is None:
            return True
        if self.below:
            return value < self.high
        return (value // 1 if whole else value) <= self.high


@dataclass(frozen=True)
class Scale:
    unit: Unit
    limit: Decimal
    steps: tuple[Step, ...] = ()
    each: Decimal | None = None  # points for each one, up to the limit

    def marks(self, value: Decimal) -> Decimal:
        """No points for a value that no step names. Where steps touch, the higher one counts."""
        if self.each is not None:
            return min(value // 1 * self.each, self.limit)
        whole = self.unit in _WHOLE
        held = [step for step in self.steps if step.holds(value, whole=whole)]
        best = max(held, key=lambda s: (s.low or Decimal(0), s.above), default=None)
        return best.marks if best else Decimal(0)


def read_bands(text: str, bands: Any, limit: Decimal) -> Scale | None:
    """`text` is the criterion, `bands` its stored column and `limit` its highest marks."""
    return _stored(bands, _plain(text), limit) if bands else _prose(_plain(text), limit)


def states_points(text: str, bands: Any, limit: Decimal) -> bool:
    """Whether the tender says which points are for what, also when `read_bands` cannot read it.
    The criterion's maximum alone says nothing: "ISO certificate (5 marks)"."""
    plain = _plain(text)
    found = list(_MARKS.finditer(plain))
    if bands or len(found) > 1:
        return True
    return bool(found) and (
        _number(found[0]["marks"]) != limit
        or _FOR_EACH.match(plain, found[0].end()) is not None
        or _condition_before(plain[: found[0].start()]) is not None
    )


# The stored column -----------------------------------------------------------------------------


def _stored(bands: Any, text: str, limit: Decimal) -> Scale | None:
    if not isinstance(bands, Sequence) or isinstance(bands, str):
        return None
    read = [_band(band) for band in bands]
    if any(one is None for one in read):
        return None
    rows = [one for one in read if one is not None]
    if any(not 0 <= marks <= limit for _, marks in rows):
        return None
    if len(rows) == 1 and _EACH.fullmatch(rows[0][0]):
        return Scale(Unit.COUNT, limit, each=rows[0][1])
    named = [unit for unit, pattern in _UNITS.items() if pattern.search(text)]
    default = named[0] if len(named) == 1 else None
    steps = []
    for words, marks in rows:
        if _NONE.fullmatch(words):
            steps.append((_unit(words), Step(marks, Decimal(0), Decimal(0))))
        elif found := _WHOLE_CONDITION.fullmatch(words):
            steps.append(_step(found, marks))
        else:
            return None
    return _scale(steps, limit, default)


def _band(band: Any) -> tuple[str, Decimal] | None:
    if not isinstance(band, Mapping) or not isinstance(band.get("if"), str):
        return None
    marks = band.get("marks")
    if isinstance(marks, bool) or not isinstance(marks, int | float):
        return None
    return _plain(band["if"]), Decimal(str(marks))


# The criterion's own words ---------------------------------------------------------------------


def _prose(text: str, limit: Decimal) -> Scale | None:
    found = list(_MARKS.finditer(text))
    if not found:
        return None
    if len(found) == 1:
        return _for_each(text, found[0], limit)
    steps = []
    start = 0
    for one in found:
        condition = _condition_before(text[start : one.start()])
        if condition is None or _FOR_EACH.match(text, one.end()):
            return None
        step = _step(condition, _number(one["marks"]))
        if step[0] is None:
            return None
        steps.append(step)
        start = one.end()
    if len(steps) < _FEWEST_STEPS or max(step.marks for _, step in steps) != limit:
        return None
    return _scale(steps, limit, None)


def _for_each(text: str, found: re.Match[str], limit: Decimal) -> Scale | None:
    before = text[: found.start()]
    named = _FOR_EACH_COUNTED.match(text, found.end()) or _EACH_BEFORE.search(before)
    bare = _EACH_ALONE.match(text, found.end())
    if not named and not (bare and _COUNTED_BEFORE.search(before)):
        return None
    each = _number(found["marks"])
    if not each or limit % each:
        return None
    return Scale(Unit.COUNT, limit, each=each)


def _condition_before(text: str) -> re.Match[str] | None:
    """The condition that ends here: "Over 3 years -"."""
    found = _CONDITION_BEFORE.search(text)
    if found is None or _OTHER_LIMIT.search(text[: found.start()]):
        return None
    return found


# Both ------------------------------------------------------------------------------------------


def _scale(
    steps: Iterable[tuple[Unit | None, Step]], limit: Decimal, default: Unit | None
) -> Scale | None:
    """Steps of one unit. `default` is for those that name none: "10+"."""
    read = list(steps)
    units = {unit for unit, _ in read if unit}
    if not units and default:
        units = {default}
    if len(units) != 1:
        return None
    return Scale(units.pop(), limit, tuple(step for _, step in read))


def _step(found: re.Match[str], marks: Decimal) -> tuple[Unit | None, Step]:
    low, high = _number(found["low"]), found["high"]
    low *= _SCALES.get(found["scale"] or "", 1)
    unit = _unit((found["before"] or "") + " " + (found["after"] or ""))
    if found["under"]:
        return unit, Step(marks, high=low, below=True)
    if high is not None:
        return unit, Step(marks, low, _number(high))
    if found["over"]:
        return unit, Step(marks, low, above=True)
    open_ended = found["from"] or found["more"] or found["more_after"]
    return unit, Step(marks, low, None if open_ended else low)


def _unit(words: str) -> Unit | None:
    return next((u for u, pattern in _UNITS.items() if pattern.search(words)), None)


def _number(text: str) -> Decimal:
    return Decimal(text.replace(",", ""))


def _plain(text: str) -> str:
    """Lower case, one kind of dash, single spaces."""
    return " ".join(re.sub(r"[–—−]", "-", text).lower().split())
