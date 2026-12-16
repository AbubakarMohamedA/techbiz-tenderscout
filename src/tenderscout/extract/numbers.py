"""Numbers in requirements (§10.2 step 4, §13.5): read into plain values, then checked against
the quoted words.

Claude writes `normalised` values as it likes: "Kshs. 150,000", "120 days", "70%". Values under a
key that holds a figure become numbers. A number that the snippet does not state, in figures or in
words, is *unconfirmed*: the item is then shown for a person to check.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

UNCONFIRMED = "unconfirmed"

# Keys that hold a figure: money, counts, periods, shares, marks.
_FIGURE_KEY = re.compile(
    r"kes|amount|value|turnover|count|quantity|number|years?$|months|days|weeks|pct"
    r"|percent|mark|score|^min_|^max_|times"
)
_FIGURE = re.compile(
    r"(?<![\d.,])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?"
    r"(?:\s*(billion|million|thousand|bn|m|k)\b)?"
)
_SCALE = {
    "k": 1e3,
    "thousand": 1e3,
    "m": 1e6,
    "million": 1e6,
    "bn": 1e9,
    "billion": 1e9,
}
_UNITS = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen"
    " fifteen sixteen seventeen eighteen nineteen"
).split()
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
_WORDS: dict[str, int] = {w: i for i, w in enumerate(_UNITS)} | {
    w: 20 + 10 * i for i, w in enumerate(_TENS)
}
_MULTIPLIERS = {"hundred": 100, "thousand": 1_000, "million": 1_000_000}


def numbers_in(text: str) -> set[float]:
    """Every number the text states, in figures (150,000; 5M; 2.5 million; 70%) or words."""
    lower = text.lower()
    found = {_figure(match) for match in _FIGURE.finditer(lower)}
    return found | set(_word_numbers(re.findall(r"[a-z]+", lower)))


def _figure(match: re.Match[str]) -> float:
    whole, fraction, scale = match.groups()
    value = float(whole.replace(",", "") + (fraction or ""))
    return _plain(value * _SCALE.get(scale or "", 1))


def _word_numbers(words: list[str]) -> Iterable[float]:
    """Runs of number words: "one hundred and twenty", "twenty one" (from twenty-one)."""
    total = current = 0
    in_number = False
    for word in [*words, "."]:
        if word in _WORDS:
            current += _WORDS[word]
            in_number = True
        elif in_number and word in _MULTIPLIERS:
            if word == "hundred":
                current *= 100
            else:
                total += current * _MULTIPLIERS[word]
                current = 0
        elif in_number and word == "and":
            continue
        elif in_number:
            yield float(total + current)
            total = current = 0
            in_number = False


def _plain(value: float) -> float:
    return float(round(value, 6))


def normalise(values: Mapping[str, Any]) -> dict[str, Any]:
    """The same keys, with figures as numbers: whole numbers as int."""
    return {key: _value(key, value) for key, value in values.items()}


def _value(key: str, value: Any) -> Any:
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, int | float):
        return _number(float(value))
    if isinstance(value, list):
        return [_value(key, item) for item in value]
    if isinstance(value, dict):
        return normalise(value)
    if isinstance(value, str) and _FIGURE_KEY.search(key.lower()):
        found = numbers_in(value)
        if len(found) == 1:
            return _number(found.pop())
    return value


def _number(value: float) -> int | float:
    return int(value) if value.is_integer() else value


def unconfirmed(values: Mapping[str, Any], snippet: str) -> list[str]:
    """The keys whose numbers the snippet does not state. Dates and flags are not looked for."""
    stated = numbers_in(snippet)
    return [
        key
        for key, value in values.items()
        if key != UNCONFIRMED
        and not all(_is_stated(n, stated) for n in _numbers_of(value))
    ]


def _numbers_of(value: Any) -> list[float]:
    if isinstance(value, bool) or value is None:
        return []
    if isinstance(value, int | float):
        return [float(value)]
    if isinstance(value, list):
        return [n for item in value for n in _numbers_of(item)]
    return []


def _is_stated(number: float, stated: set[float]) -> bool:
    """A share may be written as 0.02 and stated as 2%."""
    candidates = {_plain(number)}
    if 0 < number < 1:
        candidates.add(_plain(number * 100))
    return bool(candidates & stated)
