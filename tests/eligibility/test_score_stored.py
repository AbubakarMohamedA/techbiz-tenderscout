"""The Estimated Score without a scoring table, and what is stored (§11.9.1)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from tenderscout.db.models import (
    AuditLog,
    EligibilityAssessment,
    Requirement,
    TenderScore,
)
from tenderscout.eligibility import set_assumed_share
from tests.eligibility.asking import PERMIT, TAX, answer, in_days
from tests.eligibility.scored import (
    ISO,
    METHODOLOGY,
    YEARS,
    Tender,
    in_business,
)

pytestmark = [pytest.mark.fr("FR-030"), pytest.mark.django_db]


def test_without_a_table_the_score_is_the_share_of_requirements_met() -> None:
    answer("SINGLE_BUSINESS_PERMIT", False)
    found = Tender(*[TAX] * 18, PERMIT, method_code="RFQ").estimate()
    assert found.basis == "YES_NO_SHARE"
    assert found.score == Decimal("94.74")
    assert "18 of 19 requirements met = 95/100" in found.as_text()


def test_the_items_of_a_pass_or_fail_table_count_in_the_share() -> None:
    answer("ISO_27001", False)
    tender = Tender()
    items = (tender.criterion(ISO), tender.criterion(METHODOLOGY))
    tender.scores(*items, all_items=True)
    found = tender.estimate()
    assert (found.basis, found.pass_basis) == ("YES_NO_SHARE", "ALL_ITEMS")
    assert found.score == Decimal("66.67")  # tax and the plan, not ISO
    assert found.passes is False


def test_scored_requirements_are_used_when_no_table_was_stored() -> None:
    """The extractor gives each scored criterion its marks (FR-020), but stores no table."""
    tender = Tender(passmark=Decimal(60))
    tender.ask(
        {"text": METHODOLOGY, "stage": "TECHNICAL", "max_score": 30},
        {"text": ISO, "stage": "TECHNICAL", "max_score": 20},
    )
    answer("ISO_27001", valid_until=in_days(300))
    found = tender.estimate()
    assert found.basis == "TENDER_TABLE"
    assert found.score == 82
    assert found.passes is True
    assert any("50 marks" in note for note in found.notes)


def test_a_scoring_table_that_was_not_read_gives_no_score() -> None:
    """A pass mark says that there are points: a share of requirements would mislead."""
    found = Tender(passmark=Decimal(70)).estimate()
    assert (found.score, found.basis) == (None, None)
    assert "could not be read" in found.as_text()


def test_a_tender_without_requirements_has_no_score() -> None:
    tender = Tender()
    Requirement.objects.filter(tender=tender.row).delete()
    assert tender.estimate().score is None


def test_the_score_is_stored_with_the_citation_of_every_criterion() -> None:
    in_business(10)
    tender = Tender()
    years = tender.criterion(YEARS, 20, bands=[{"if": "10+ years", "marks": 20}])
    tender.scores(years, tender.criterion(METHODOLOGY, 80), pass_mark=70)
    tender.estimate()
    [row] = TenderScore.objects.filter(tender=tender.row)
    assert (row.lot, row.basis, row.mandatory_status) == (
        "ALL",
        "TENDER_TABLE",
        "PASS",
    )
    assert (row.mandatory_met, row.mandatory_total) == (1, 1)
    assert (row.certain_points, row.assumed_points, row.waiting_points) == (20, 56, 0)
    assert (row.technical_estimate, row.pass_mark) == (76, 70)
    assert (row.pass_basis, row.at_risk_criteria) == ("SCORE", 0)
    criteria = row.breakdown["criteria"]
    assert [c["type"] for c in criteria] == ["CERTAIN", "ASSUMED"]
    assert [(c["max"], c["ours"]) for c in criteria] == [(20, 20), (80, 56)]
    assert all(c["citation_id"] for c in criteria)
    assessment = EligibilityAssessment.objects.get(tender=tender.row)
    assert assessment.technical_est_score == 76


def test_the_same_score_again_stores_nothing_new() -> None:
    tender = Tender()
    tender.scores(tender.criterion(METHODOLOGY, 100))
    assert tender.estimate() == tender.estimate()
    assert TenderScore.objects.count() == 1
    rows = AuditLog.objects.filter(details__decision="estimated score")
    assert rows.count() == 1
    answer("TAX_COMPLIANCE", False)
    tender.estimate()
    assert TenderScore.objects.count() == 2


def test_the_bid_manager_can_change_the_assumed_share_of_one_tender() -> None:
    tender, other = Tender(), Tender()
    for one in (tender, other):
        one.scores(one.criterion(METHODOLOGY, 100))
    [found] = set_assumed_share(tender.id, 50, by="BID_MANAGER")
    assert found.score == 50
    assert tender.estimate().score == 50  # it stays for the next runs
    assert other.estimate().score == 70
    assert AuditLog.objects.filter(
        actor="BID_MANAGER", details__decision="estimated score"
    ).exists()
    [found] = set_assumed_share(tender.id, None, by="BID_MANAGER")
    assert found.score == 70
    with pytest.raises(ValueError, match="0 to 100"):
        set_assumed_share(tender.id, 101, by="BID_MANAGER")


def test_the_text_shows_where_points_are_missed_and_its_limits() -> None:
    answer("ISO_27001", False)
    tender = Tender()
    tender.scores(tender.criterion(METHODOLOGY, 95), tender.criterion(ISO, 5))
    text = tender.estimate().as_text()
    assert "Certain: 0 · Assumed: 66.5 (70% of the points)" in text
    assert f"{ISO} (−5, «section-iii», p. 1)" in text
    assert "This is an estimate" in text
