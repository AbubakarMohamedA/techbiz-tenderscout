"""Puts an analysis and a bot answer into the same terms: types, thresholds, pass marks.

The analyses use free names. The requirement types are those of blueprint §10.3 plus the ones the
21 tenders added (`BOT-REQUIREMENTS-DELTA.md` §3.3); every other name becomes the stage's OTHER_
type and keeps its own name as a label.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from common.app_config_models import METHOD_CODES
from tenderscout.evaluation.model import ALL_LOTS, FixtureError, PassMark
from tenderscout.extract.taxonomy import REQUIREMENT_TYPES

__all__ = [
    "REQUIREMENT_TYPES",
    "canonical_type",
    "method_code",
    "pass_marks",
    "thresholds",
]
_SPELLINGS = {
    "BENEFICIAL_OWNERSHIP_DISCLOSURE": "BENEFICIAL_OWNERSHIP",
    "ES_SEA_SH_DECLARATION": "SEA_SH_DECLARATION",
}

# Threshold name -> the names the analyses use for it. Other keys are notes, not thresholds.
_THRESHOLD_NAMES = {
    "amount_kes": "amount_kes",
    "min_value_kes": "min_value_kes min_avg_turnover_kes min_turnover_each_year_kes"
    " min_liquid_resources_kes similarity_min_value_kes",
    "count": "count",
    "quantity": "quantity",
    "min_years": "min_years",
    "within_years": "within_years similarity_within_years years",
    "within_months": "within_months max_age_months issued_within_months"
    " dated_within_months",
    "not_before": "not_before issued_on_or_after oldest_issue_date since",
    "valid_days": "valid_days days validity_days valid_days_from_opening",
    "valid_days_beyond_validity": "valid_days_beyond_validity"
    " valid_days_beyond_bid_validity valid_days_beyond_tender_validity",
    "valid_until": "valid_until",
    "min_pct": "min_pct min_local_pct min_local_content_pct min_local_percent",
    "grade": "grade icta_category",
    "max_tenders": "max_tenders max_tenders_per_firm max_bids",
    "times_bid_price": "times_bid_price min_turnover_multiple_of_bid_price",
}
_THRESHOLDS = {
    alias: name
    for name, aliases in _THRESHOLD_NAMES.items()
    for alias in aliases.split()
}

type Thresholds = dict[str, frozenset[float | str]]


def canonical_type(
    stage: str, name: str, normalised: Mapping[str, Any]
) -> tuple[str, str | None]:
    """The type name used for comparison, and the original name when it became OTHER_."""
    if name == "TENDER_SECURITY" and _is_declaration(normalised):
        return "TENDER_SECURING_DECLARATION", None
    name = _SPELLINGS.get(name, name)
    if name in REQUIREMENT_TYPES:
        return name, None
    return f"OTHER_{stage}", name


def _is_declaration(normalised: Mapping[str, Any]) -> bool:
    """A tender-securing declaration costs nothing; the analyses file it as a security."""
    if normalised.get("declaration_required") is True:
        return True
    kinds = (normalised.get("form"), normalised.get("security_kind"))
    return any(_words(str(k)) == "tender securing declaration" for k in kinds)


def _words(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9.]+", text.lower()))


def thresholds(normalised: Mapping[str, Any]) -> Thresholds:
    """The values that decide whether two items ask for the same thing. A list holds the
    values of a conflict in the documents: any of them is right."""
    found: dict[str, set[float | str]] = {}
    for key, value in normalised.items():
        name = _THRESHOLDS.get(key)
        if name is None:
            continue
        for item in value if isinstance(value, list) else [value]:
            if isinstance(item, int | float | str) and not isinstance(item, bool):
                found.setdefault(name, set()).add(_comparable(item))
    return {name: frozenset(values) for name, values in found.items()}


def _comparable(value: float | str) -> float | str:
    try:
        return float(str(value).replace(",", ""))
    except ValueError:
        return " ".join(str(value).casefold().split())


def method_code(name: str) -> str:
    """The blueprint's method code (§9.7). A request for bids is an open tender there."""
    code = "OPEN" if name == "RFB" else name
    if code not in METHOD_CODES:
        raise FixtureError(f"method {name} has no method code")
    return code


def pass_marks(evaluation: Mapping[str, Any]) -> tuple[PassMark, ...]:
    """Technical pass marks as marks and as score out of 100; empty when none is stated."""
    cited = evaluation["technical_pass_mark"]
    if cited is None:
        return ()
    value = cited["value"]
    if isinstance(value, str):  # "Pass/Fail: every item must be met"
        return (PassMark(ALL_LOTS, "ALL_ITEMS", None, None, None),)
    if isinstance(value, dict):  # per lot, on a stated scale
        return tuple(
            PassMark(lot, "SCORE", None, _positive(mark, value) * 100 / scale, None)
            for scale in [_positive(value.get("scale", 100), value)]
            for lot, mark in value.items()
            if lot != "scale"
        )
    total = sum(c["max_points"] or 0 for c in evaluation["criteria"])
    return (_one_pass_mark(_positive(value, value), float(total)),)


def _positive(number: Any, value: Any) -> float:
    if isinstance(number, bool) or not isinstance(number, int | float) or number <= 0:
        raise FixtureError(f"unreadable pass mark {value!r}")
    return float(number)


def _one_pass_mark(value: float, total: float) -> PassMark:
    """The analyses store marks (T10: 40 of 50) or a score out of 100 (T09: 80 for the same
    table). It is a score when the table has fewer marks than that, or more than 100."""
    if not total:
        raise FixtureError(f"pass mark {value:g} without a table of marks")
    if value > total or total > 100:  # noqa: PLR2004 - the score scale
        return PassMark(ALL_LOTS, "SCORE", value * total / 100, value, total)
    return PassMark(ALL_LOTS, "MARKS", value, value * 100 / total, total)
