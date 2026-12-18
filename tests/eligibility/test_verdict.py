"""The verdict rules of §11.2, and what is stored."""

from __future__ import annotations

from typing import Any

import pytest

from tenderscout.catalogue.store import load_sample, set_lead_time
from tenderscout.db.models import AuditLog, EligibilityAssessment, RequirementMatch
from tenderscout.eligibility import assess
from tests.eligibility.asking import (
    DAYS_LEFT,
    PERMIT,
    TAX,
    TURNOVER,
    answer,
    asking,
    in_days,
)

pytestmark = [pytest.mark.fr("FR-029"), pytest.mark.django_db]
ISO: dict[str, Any] = {
    "text": "Valid ISO 27001 certificate",
    "requirement_type": "CERTIFICATION_ISO",
}
ODPC: dict[str, Any] = {
    "text": "ODPC registration certificate",
    "requirement_type": "DATA_PROTECTION_REGISTRATION",
}
ODD: dict[str, Any] = {
    "text": "Must hold a drone pilot permit",
    "requirement_type": "OTHER_MANDATORY",
}


def verdict(*asked: Any, **tender: Any) -> str | None:
    found: str | None = assess(asking(*asked, **tender).pk).verdict
    return found


@pytest.fixture(autouse=True)
def _tax_is_held() -> None:
    answer("TAX_COMPLIANCE", valid_until=in_days(300))


# The listed tests ------------------------------------------------------------------------------


def test_a_mandatory_hard_gap_is_not_eligible() -> None:
    answer("TURNOVER_AVG_3Y", None, number_value=45000000)
    found = assess(asking(TAX, TURNOVER).pk)
    assert found.verdict == "NOT_ELIGIBLE"
    assert "195,000,000" in (found.summary or "")
    assert "«Tender document», p. 2, MR9" in (found.summary or "")


def test_an_obtainable_compliance_gap_is_eligible_with_gaps() -> None:
    answer("SINGLE_BUSINESS_PERMIT", False)
    found = assess(asking(TAX, PERMIT).pk)
    assert found.verdict == "ELIGIBLE_WITH_GAPS"
    assert "business permit" in (found.summary or "").lower()


def test_a_low_average_confidence_needs_review() -> None:
    assert verdict(TAX, TAX | {"confidence": 0.54}) == "NEEDS_REVIEW"  # 0.745
    assert verdict(TAX, TAX | {"confidence": 0.55}) == "ELIGIBLE"  # 0.75
    answer("ISO_27001", valid_until=in_days(300))
    scored = ISO | {"stage": "TECHNICAL", "confidence": 0.1}
    assert verdict(TAX, scored) == "ELIGIBLE"  # the average is over MANDATORY


# The other branches ----------------------------------------------------------------------------


def test_everything_met_is_eligible() -> None:
    found = assess(asking(TAX).pk)
    assert found.verdict == "ELIGIBLE"
    assert (found.mandatory_met, found.mandatory_total) == (1, 1)


def test_a_gap_that_takes_longer_than_the_days_left_is_not_eligible() -> None:
    answer("ISO_27001", False)  # the sample: not inside a tender period
    assert verdict(TAX, ISO) == "NOT_ELIGIBLE"
    answer("ODPC_REGISTRATION", False)  # the sample: 14 days
    assert verdict(TAX, ODPC) == "ELIGIBLE_WITH_GAPS"
    load_sample()
    set_lead_time("ODPC_REGISTRATION", "3 weeks", by="COMPLIANCE_OFFICER")
    assert verdict(TAX, ODPC) == "NOT_ELIGIBLE"


def test_icta_accreditation_not_held_is_not_eligible() -> None:
    """Risk 13 of §21: it takes long, so the tender is out until we hold it."""
    answer("ICTA_ACCREDITATION", False)
    icta = {"text": "ICTA accreditation", "requirement_type": "ICTA_ACCREDITATION"}
    assert verdict(TAX, icta) == "NOT_ELIGIBLE"


def test_a_gap_in_a_scored_item_does_not_decide() -> None:
    answer("ISO_27001", False)
    assert verdict(TAX, ISO | {"stage": "TECHNICAL"}) == "ELIGIBLE"


def test_an_unanswered_mandatory_item_needs_review() -> None:
    found = assess(asking(TAX, PERMIT).pk)
    assert found.verdict == "NEEDS_REVIEW"
    assert "SINGLE_BUSINESS_PERMIT" in (found.summary or "")


def test_a_mandatory_item_nobody_can_match_is_a_gap() -> None:
    assert verdict(TAX, ODD) == "ELIGIBLE_WITH_GAPS"


def test_too_few_similar_projects_is_a_gap_though_they_are_scored() -> None:
    projects = {
        "text": "Three similar projects in the last five years",
        "requirement_type": "SIMILAR_PROJECTS",
        "stage": "TECHNICAL",
        "normalised": {"count": 3, "within_years": 5},
    }
    found = assess(asking(TAX, projects).pk)
    assert found.verdict == "ELIGIBLE_WITH_GAPS"
    assert "Evidence not available" in (found.summary or "")


def test_without_a_closing_date_or_requirements_it_needs_review() -> None:
    assert verdict(TAX, closing_at=None) == "NEEDS_REVIEW"
    assert verdict() == "NEEDS_REVIEW"
    assert verdict(TAX | {"stage": "TECHNICAL"}) == "NEEDS_REVIEW"


def test_a_gap_of_one_lot_does_not_rule_out_the_others() -> None:
    answer("TURNOVER_AVG_3Y", None, number_value=45000000)
    answer("SINGLE_BUSINESS_PERMIT", valid_until=in_days(300))
    one, two = TURNOVER | {"lot_no": "1"}, PERMIT | {"lot_no": "2"}
    assert verdict(TAX, one, two) == "ELIGIBLE_WITH_GAPS"
    assert verdict(TAX, one, TURNOVER | {"lot_no": "2"}) == "NOT_ELIGIBLE"


# AGPO reservation ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("held", "ours", "reserved", "expected"),
    [
        (True, "Youth", "AGPO_YOUTH", "ELIGIBLE"),
        (True, "Youth", "AGPO_ANY", "ELIGIBLE"),
        (True, "Women", "AGPO_YOUTH", "NOT_ELIGIBLE"),
        (False, None, "AGPO_YOUTH", "NOT_ELIGIBLE"),
        (None, None, "AGPO_YOUTH", "NEEDS_REVIEW"),
        (True, None, "AGPO_YOUTH", "NEEDS_REVIEW"),  # the group is not recorded
        (True, "Youth", "AGPO_PWD,AGPO_YOUTH", "NEEDS_REVIEW"),  # they disagree
    ],
)
def test_a_reserved_tender_needs_the_certificate_of_its_group(
    held: bool | None, ours: str | None, reserved: str, expected: str
) -> None:
    until = in_days(300) if held else None
    answer("AGPO_CERT", held, text_value=ours, valid_until=until)
    assert verdict(TAX, reserved_group=reserved) == expected


def test_the_reservation_decides_for_the_certificate_itself() -> None:
    agpo = {"text": "AGPO certificate (Youth)", "requirement_type": "AGPO_CERT"}
    answer("AGPO_CERT", text_value="Women", valid_until=in_days(300))
    tender = asking(TAX, agpo, reserved_group="AGPO_YOUTH")
    assert assess(tender.pk).verdict == "NOT_ELIGIBLE"
    # The status is sealed (FR-048, ADR 0052): compared in Python, not in SQL.
    statuses = [match.status for match in RequirementMatch.objects.all()]
    assert statuses.count("NOT_MET") == 1


def test_an_expired_agpo_certificate_does_not_count() -> None:
    answer("AGPO_CERT", text_value="Youth", valid_until=in_days(-1))
    assert verdict(TAX, reserved_group="AGPO_YOUTH") == "NOT_ELIGIBLE"
    answer("AGPO_CERT", text_value="Youth", valid_until=in_days(DAYS_LEFT - 1))
    assert verdict(TAX, reserved_group="AGPO_YOUTH") == "ELIGIBLE_WITH_GAPS"


def test_an_agpo_certificate_if_applicable_is_not_asked_of_us() -> None:
    agpo = {"text": "AGPO certificate, if applicable", "requirement_type": "AGPO_CERT"}
    answer("AGPO_CERT", False)
    assert verdict(TAX, agpo) == "ELIGIBLE"


# What is stored --------------------------------------------------------------------------------


def test_every_requirement_gets_a_row_and_the_verdict_an_audit_row() -> None:
    tender = asking(TAX, ISO | {"stage": "TECHNICAL"})
    found = assess(tender.pk)
    assert RequirementMatch.objects.filter(assessment=found).count() == 2
    assert (found.lot, found.fit_score) == ("ALL", None)
    [row] = AuditLog.objects.filter(
        action="DECISION", entity="eligibility_assessment", entity_id=str(found.pk)
    )
    assert row.details is not None
    assert row.details["verdict"] == found.verdict
    assert row.details["tender_id"] == tender.pk


def test_the_same_answer_again_stores_nothing_new() -> None:
    tender = asking(TAX)
    first = assess(tender.pk)
    assert assess(tender.pk).pk == first.pk
    answer("TAX_COMPLIANCE", False)
    second = assess(tender.pk)
    assert second.verdict == "ELIGIBLE_WITH_GAPS"
    assert EligibilityAssessment.objects.filter(tender=tender).count() == 2


def test_it_is_made_again_when_the_requirements_were_read_again() -> None:
    tender = asking(TAX)
    first = assess(tender.pk)
    RequirementMatch.objects.filter(assessment=first).delete()  # as the extractor does
    assert assess(tender.pk).pk != first.pk
