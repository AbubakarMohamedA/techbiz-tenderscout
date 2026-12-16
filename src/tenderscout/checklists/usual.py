"""The thresholds of a checklist item: what a tender states, what is usual, and how both read
(§15.10.3, Changed). Only values that can be compared: no calendar dates."""

from __future__ import annotations

import re
from typing import Any

from django.conf import settings

from tenderscout.evaluation.normalise import thresholds

type Value = float | str
type Values = dict[str, set[Value]]

# The usual values that the words of the sample state (`threshold` in sample.yaml). Where the sample
# gives a range, or a value of one tender, there is no usual value.
SAMPLE_USUAL: dict[str, dict[str, int]] = {
    "AUDITED_ACCOUNTS_YEARS": {"within_years": 3, "count": 3},
    "BANK_REFERENCE": {"within_months": 12},
    "CLIENT_REFERENCES": {"count": 3, "within_years": 5},
    "CR12": {"within_months": 6},
    "LITIGATION_REGISTER": {"within_years": 5},
    "SIMILAR_PROJECTS_COMPLETED": {"within_years": 5},
}

_WORDS = {
    "amount_kes": "KES {}",
    "min_value_kes": "at least KES {}",
    "count": "{} required",
    "quantity": "{} required",
    "min_years": "at least {} years",
    "within_years": "the last {} years",
    "within_months": "within {} months",
    "valid_days": "{} days",
    "valid_days_beyond_validity": "{} days beyond the tender validity",
    "min_pct": "at least {}%",
    "grade": "{}",
    "max_tenders": "at most {} tenders",
    "times_bid_price": "{} times the bid price",
}
_FINANCIAL_YEAR = re.compile(r"(19|20)\d\d\s*[/-]\s*\d\d(\d\d)?")


def stated(normalised: dict[str, Any] | None) -> Values:
    """What one requirement states. Years by name (accounts for 2023, 2024 and 2025) become their
    number, unless the number is stated too."""
    read = thresholds(normalised or {})
    found = {name: set(values) for name, values in read.items() if name in _WORDS}
    years = {v for v in found.get("within_years", set()) if _is_a_year(v)}
    if years:
        found["within_years"] = found["within_years"] - years or {float(len(years))}
    return found


def usual(key: str, recorded: dict[str, Any] | None) -> dict[str, Value]:
    """The usual value per threshold: the one most learned tenders state. Where the sample has one,
    it stays until there are enough learned tenders (`min_examples_for_own_checklist`)."""
    enough = settings.TENDERSCOUT_CONFIG.settings.checklists
    sample = SAMPLE_USUAL.get(key, {})
    found: dict[str, Value] = {name: float(value) for name, value in sample.items()}
    for name, seen in (recorded or {}).get("learned", {}).items():
        few = seen["stated"] < enough.min_examples_for_own_checklist
        values = {_value(text): count for text, count in seen["values"].items()}
        if name not in _WORDS or (name in sample and few):
            continue
        if name == "within_years" and any(_is_a_year(v) for v in values):
            continue  # a list of years, counted apart: says nothing about their number
        found.pop(name, None)
        most = [v for v, count in values.items() if count * 2 > seen["stated"]]
        if len(most) == 1:
            found[name] = most[0]
    return found


def differing(values: set[Value], usual_value: Value) -> set[Value]:
    return {v for v in values if _short(v) != _short(usual_value)}


def phrase(name: str, values: set[Value]) -> str:
    ordered = sorted(values, key=lambda v: (isinstance(v, str), v))
    return " or ".join(_WORDS[name].format(_text(value)) for value in ordered)


def phrases(values: Values) -> str:
    return "; ".join(phrase(name, values[name]) for name in _WORDS if name in values)


def number(value: float) -> str:
    return f"{value:,.2f}".removesuffix(".00")


def _is_a_year(value: Value) -> bool:
    if isinstance(value, str):
        return _FINANCIAL_YEAR.fullmatch(value) is not None
    return 1990 <= value < 2100  # noqa: PLR2004 - a calendar year, not a number of years


def _text(value: Value) -> str:
    return value.upper() if isinstance(value, str) else number(value)


def _short(value: Value) -> str:
    """The checklists keep learned numbers to six digits."""
    return value if isinstance(value, str) else f"{value:g}"


def _value(text: str) -> Value:
    try:
        return float(text.replace(",", ""))
    except ValueError:
        return text
