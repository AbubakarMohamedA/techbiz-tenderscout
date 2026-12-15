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

_BLUEPRINT_TYPES = """
REGISTRATION_CERT CR12_DIRECTORS TAX_COMPLIANCE SINGLE_BUSINESS_PERMIT AGPO_CERT
ICTA_ACCREDITATION PROFESSIONAL_BODY TENDER_SECURITY FORM_OF_TENDER_SIGNED
CONFIDENTIAL_BUSINESS_QUESTIONNAIRE SELF_DECLARATION_NOT_DEBARRED SELF_DECLARATION_ETHICS
POWER_OF_ATTORNEY PAGINATION_SERIALISATION BID_VALIDITY MANUFACTURER_AUTHORISATION
AUDITED_ACCOUNTS OTHER_MANDATORY
SIMILAR_PROJECTS CLIENT_REFERENCES KEY_STAFF METHODOLOGY_WORKPLAN TECH_SPEC_COMPLIANCE
FUNCTIONAL_REQUIREMENT NON_FUNCTIONAL_REQUIREMENT DEMO_PRESENTATION SUPPORT_SLA CERTIFICATION_ISO
DATA_PROTECTION_REGISTRATION OTHER_TECHNICAL
PRICE_SCHEDULE FINANCIAL_CAPACITY BANK_STATEMENTS LINE_OF_CREDIT PAYMENT_TERMS CURRENCY_TAX
AWARD_METHOD
DUE_DILIGENCE SITE_VISIT_OFFICE ORIGINAL_DOCS
"""
_ADDED_TYPES = """
BENEFICIAL_OWNERSHIP SELF_DECLARATION_NO_CORRUPTION LITIGATION_HISTORY
CONFLICT_OF_INTEREST_DECLARATION CERT_INDEPENDENT_TENDER_DETERMINATION
CONTRACT_NON_PERFORMANCE_HISTORY LOCAL_CONTENT_40PCT ELIGIBILITY_NATIONALITY NO_PUBLIC_OFFICIALS
JV_LETTER_OF_INTENT ELIGIBILITY_DEBARMENT TENDER_SECURING_DECLARATION LOCAL_REPRESENTATIVE
CA_LICENCE BANK_REFERENCE_LETTER COMPANY_PROFILE
TRAINING SOFTWARE_LIST_IP OEM_PARTNER_CERTIFICATE PRODUCT_LITERATURE DATA_MIGRATION HARDWARE_SPEC
WORK_SAMPLES
RECURRENT_COST_PRICING PRICE_BREAKDOWN OTHER_FINANCIAL
PERFORMANCE_SECURITY PROFESSIONAL_INDEMNITY_INSURANCE OTHER_POST_QUALIFICATION
SEA_SH_DECLARATION CODE_OF_CONDUCT_ES ES_MANAGEMENT_PLAN
"""
REQUIREMENT_TYPES = frozenset((_BLUEPRINT_TYPES + _ADDED_TYPES).split())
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
