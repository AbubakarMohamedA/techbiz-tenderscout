"""Document-type items and figures against the Compliance Register (§11.1, §12.3)."""

from __future__ import annotations

from typing import Any

import pytest

from tenderscout.db.models import RequirementMatch
from tenderscout.eligibility import assess
from tests.eligibility.asking import (
    DAYS_LEFT,
    TAX,
    TURNOVER,
    answer,
    asking,
    in_days,
    the_match,
)

pytestmark = [pytest.mark.fr("FR-029"), pytest.mark.django_db]


def matched(requirement: dict[str, Any], **tender: Any) -> RequirementMatch:
    return the_match(assess(asking(requirement, **tender).pk))


# The listed tests ------------------------------------------------------------------------------


def test_a_held_item_valid_after_closing_is_met() -> None:
    answer("TAX_COMPLIANCE", valid_until=in_days(DAYS_LEFT + 1))
    found = matched(TAX)
    assert found.status == "MET"
    assert found.evidence_compliance_key is not None
    assert found.evidence_compliance_key.key == "TAX_COMPLIANCE"
    assert f"{in_days(DAYS_LEFT + 1):%d/%m/%Y}" in (found.explanation or "")


def test_a_held_item_that_runs_out_before_closing_is_partial_renew_before() -> None:
    answer("TAX_COMPLIANCE", valid_until=in_days(DAYS_LEFT - 1))
    found = matched(TAX)
    assert found.status == "PARTIAL"
    renew = f"Renew before {in_days(DAYS_LEFT):%d/%m/%Y}"
    assert renew in (found.explanation or "")


def test_a_held_item_without_a_date_is_met_with_expiry_date_not_recorded() -> None:
    answer("TAX_COMPLIANCE")
    found = matched(TAX)
    assert found.status == "MET"
    assert "expiry date not recorded" in (found.explanation or "")


# More of §11.1 and §12.3 -----------------------------------------------------------------------


def test_the_closing_day_itself_is_enough() -> None:
    answer("TAX_COMPLIANCE", valid_until=in_days(DAYS_LEFT))
    assert matched(TAX).status == "MET"


def test_an_item_that_has_already_run_out_is_not_met() -> None:
    answer("TAX_COMPLIANCE", valid_until=in_days(-1))
    found = matched(TAX)
    assert found.status == "NOT_MET"
    assert "ran out" in (found.explanation or "")


@pytest.mark.parametrize(("held", "status"), [(False, "NOT_MET"), (None, "UNKNOWN")])
def test_not_held_is_not_met_and_not_answered_is_unknown(
    held: bool | None, status: str
) -> None:
    answer("TAX_COMPLIANCE", held)
    assert matched(TAX).status == status


def test_an_item_new_to_the_register_is_added_as_a_question() -> None:
    found = matched(TAX)
    assert found.status == "UNKNOWN"
    assert found.evidence_compliance_key is not None
    assert found.evidence_compliance_key.key == "TAX_COMPLIANCE"
    assert found.evidence_compliance_key.held is None


def test_valid_for_the_tender_validity_is_held_against_its_end() -> None:
    answer("TAX_COMPLIANCE", valid_until=in_days(DAYS_LEFT + 30))
    asked = TAX | {"text": "Tax compliance certificate valid for the tender validity"}
    assert matched(asked, bid_validity_days=120).status == "PARTIAL"
    assert matched(asked, bid_validity_days=10).status == "MET"
    unknown = matched(asked)
    assert unknown.status == "PARTIAL"
    assert "validity period is not known" in (unknown.explanation or "")


@pytest.mark.parametrize(("months", "status"), [(6, "MET"), (3, "NOT_MET")])
def test_a_cr12_is_as_old_as_the_tender_allows(months: int, status: str) -> None:
    answer("CR12", issued_on=in_days(-120))
    asked = {
        "text": f"CR12 issued within {months} months",
        "requirement_type": "CR12_DIRECTORS",
        "normalised": {"within_months": months},
    }
    assert matched(asked).status == status


def test_a_cr12_may_have_to_be_issued_after_a_date() -> None:
    answer("CR12", issued_on=in_days(-10))
    asked = {"text": "CR12", "requirement_type": "CR12_DIRECTORS"}
    early = asked | {"normalised": {"not_before": f"{in_days(-5)}+03:00"}}
    late = asked | {"normalised": {"not_before": f"{in_days(-15)}+03:00"}}
    unreadable = asked | {"normalised": {"not_before": "last year"}}
    assert matched(early).status == "NOT_MET"
    assert matched(late).status == "MET"
    assert matched(unreadable).status == "MET"


def test_a_grade_that_the_register_does_not_show_is_not_taken_as_held() -> None:
    icta = {
        "text": "ICTA accreditation, ICTA 3 or higher",
        "requirement_type": "ICTA_ACCREDITATION",
        "normalised": {"grade": "ICTA 3"},
    }
    until = in_days(DAYS_LEFT + 90)
    for ours, status in [("ICTA 2", "MET"), ("ICTA 5", "PARTIAL"), (None, "PARTIAL")]:
        answer("ICTA_ACCREDITATION", valid_until=until, text_value=ours)
        assert matched(icta).status == status


@pytest.mark.parametrize(("ours", "status"), [(195000000, "MET"), (45e6, "NOT_MET")])
def test_a_figure_is_compared_and_ours_is_not_written_down(
    ours: float, status: str
) -> None:
    answer("TURNOVER_AVG_3Y", None, number_value=ours)
    found = matched(TURNOVER)
    assert found.status == status
    assert "195,000,000" in (found.explanation or "")
    assert "45,000,000" not in (found.explanation or "")


def test_a_figure_that_the_quote_does_not_state_is_for_a_person() -> None:
    answer("TURNOVER_AVG_3Y", None, number_value=45e6)
    doubtful = {"min_value_kes": 195000000, "unconfirmed": ["min_value_kes"]}
    assert matched(TURNOVER | {"normalised": doubtful}).status == "UNKNOWN"


def test_a_figure_the_tender_leaves_blank_cannot_be_compared() -> None:
    answer("TURNOVER_AVG_3Y", None, number_value=45e6)
    assert matched(TURNOVER | {"normalised": {}}).status == "UNKNOWN"


def test_accounts_for_named_years_are_counted() -> None:
    answer("AUDITED_ACCOUNTS_YEARS", None, number_value=3)
    accounts = {
        "text": "Audited accounts for 2023, 2024 and 2025",
        "requirement_type": "AUDITED_ACCOUNTS",
        "normalised": {"within_years": [2023, 2024, 2025]},
    }
    assert matched(accounts).status == "MET"
    answer("AUDITED_ACCOUNTS_YEARS", None, number_value=2)
    assert matched(accounts).status == "NOT_MET"


def test_two_items_in_one_requirement_give_the_worse_answer() -> None:
    answer("ISO_9001", valid_until=in_days(300))
    answer("ISO_27001", False)
    both = {
        "text": "ISO 9001 and ISO 27001 certificates",
        "requirement_type": "CERTIFICATION_ISO",
    }
    found = matched(both)
    assert found.status == "NOT_MET"
    assert found.evidence_compliance_key is not None
    assert found.evidence_compliance_key.key == "ISO_27001"


# Papers, securities and rules ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("requirement_type", "text"),
    [
        ("FORM_OF_TENDER_SIGNED", "Duly signed Form of Tender"),
        ("SELF_DECLARATION_NOT_DEBARRED", "Self-declaration SD1"),
        ("CONFIDENTIAL_BUSINESS_QUESTIONNAIRE", "Filled questionnaire"),
        ("TENDER_SECURING_DECLARATION", "Signed tender-securing declaration"),
        ("PAGINATION_SERIALISATION", "All pages numbered"),
        ("OTHER_MANDATORY", "Only one proposal per consultant"),
    ],
)
def test_forms_declarations_and_rules_are_met_to_prepare(
    requirement_type: str, text: str
) -> None:
    found = matched({"text": text, "requirement_type": requirement_type})
    assert found.status == "MET"
    assert "prepar" in (found.explanation or "").lower()


def test_a_tender_security_is_partial_with_amount_and_form() -> None:
    answer("BID_SECURITY_FACILITY", valid_until=in_days(300), number_value=1000000)
    security = {
        "text": "Tender security of KES 200,000 as a bank guarantee",
        "requirement_type": "TENDER_SECURITY",
        "normalised": {"amount_kes": 200000, "form": "bank guarantee"},
    }
    found = matched(security)
    assert found.status == "PARTIAL"
    assert "KES 200,000" in (found.explanation or "")
    assert "bank guarantee" in (found.explanation or "")


def test_what_the_tender_rules_out_is_not_applicable() -> None:
    none = {
        "text": "Tender security is not required",
        "requirement_type": "TENDER_SECURITY",
    }
    assert matched(none).status == "NOT_APPLICABLE"


@pytest.mark.parametrize(
    ("requirement_type", "text"),
    [
        ("OTHER_MANDATORY", "State-owned enterprises are eligible only if autonomous"),
        ("LOCAL_CONTENT_40PCT", "Foreign tenderers must source 40% locally"),
        ("JV_LETTER_OF_INTENT", "In case of JV, attach the letter of intent"),
        ("OTHER_MANDATORY", "JV shall not subcontract more than 10 percent"),
    ],
)
def test_a_rule_for_other_kinds_of_tenderers_is_not_applicable(
    requirement_type: str, text: str
) -> None:
    found = matched({"text": text, "requirement_type": requirement_type})
    assert found.status == "NOT_APPLICABLE"


def test_an_open_question_says_what_true_means() -> None:
    debarred = {
        "text": "A firm debarred by PPRA is ineligible",
        "requirement_type": "ELIGIBILITY_DEBARMENT",
    }
    text = matched(debarred).explanation or ""
    assert "Can we meet this: Eligibility debarment?" in text
    assert "/comply ELIGIBILITY_DEBARMENT" in text


def test_what_no_rule_recognises_is_unknown_for_a_person() -> None:
    odd = {
        "text": "Must hold a drone pilot permit",
        "requirement_type": "OTHER_MANDATORY",
    }
    found = matched(odd)
    assert found.status == "UNKNOWN"
    assert found.evidence_compliance_key is None


def test_a_function_of_the_system_is_not_claimed() -> None:
    function = {
        "text": "The system shall verify documents by QR code",
        "requirement_type": "FUNCTIONAL_REQUIREMENT",
        "stage": "TECHNICAL",
    }
    assert matched(function).status == "UNKNOWN"
