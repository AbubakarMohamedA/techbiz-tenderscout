"""The Estimated Score: how evaluators would mark us, out of 100 (§11.9.1)."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import pytest

from tenderscout.db.models import (
    ComplianceItem,
    TenderScore,
)
from tenderscout.eligibility import estimate
from tenderscout.eligibility.marking import Kind
from tenderscout.scoring import ScoringTable
from tests.eligibility.asking import PERMIT, TAX, TURNOVER, answer
from tests.eligibility.scored import (
    ISO,
    METHODOLOGY,
    YEARS,
    YEARS_BANDS,
    Tender,
    in_business,
    only,
    points,
)

pytestmark = [pytest.mark.fr("FR-030"), pytest.mark.django_db]


# The listed tests -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("years", "expected"),
    [(12, 5), (10, 5), (9.5, 4), (8, 4), (7, 3), (6, 3), (5, 2), (4.9, 0), (0, 0)],
)
def test_point_bands_give_exactly_the_points_of_a_manual_calculation(
    years: float, expected: int
) -> None:
    in_business(years)
    mark = only(Tender(), YEARS, 5, bands=YEARS_BANDS)
    assert (mark.kind, mark.marks) == (Kind.CERTAIN, expected)


def test_a_subjective_criterion_gets_the_configured_share() -> None:
    tender = Tender()
    tender.scores(tender.criterion(METHODOLOGY, 100))
    found = tender.estimate()
    assert points(found) == (0, 70, 0)
    assert found.score == 70


def test_an_unanswered_criterion_scores_0_and_is_listed_as_waiting() -> None:
    tender = Tender()
    tender.scores(
        tender.criterion(YEARS, 40, bands=[{"if": "5+ years", "marks": 40}]),
        tender.criterion(METHODOLOGY, 60),
    )
    found = tender.estimate()
    assert points(found) == (0, 42, 40)
    assert found.score == 42
    [waiting] = [m for m in found.marks if m.kind is Kind.WAITING]
    assert waiting.item.text == YEARS
    assert waiting.marks == 0
    assert "/comply YEARS_IN_BUSINESS" in waiting.why
    assert "Waiting for answers: 40" in found.as_text()
    # The question is open in the register, so the team is asked.
    assert ComplianceItem.objects.filter(pk="YEARS_IN_BUSINESS").exists()


def test_a_mandatory_item_we_lack_is_a_fail_with_the_would_be_score_greyed() -> None:
    answer("SINGLE_BUSINESS_PERMIT", False)
    tender = Tender(TAX, PERMIT)
    tender.scores(tender.criterion(METHODOLOGY, 100), pass_mark=60)
    found = tender.estimate()
    assert (found.gate.status, found.gate.met, found.gate.total) == ("FAIL", 1, 2)
    assert found.greyed
    assert found.score == 70  # what we would get after fixing it
    text = found.as_text()
    assert "FAIL" in text
    assert "Would be disqualified unless fixed" in text
    assert "would be 70/100" in text


def test_a_table_that_totals_80_is_scaled_to_100() -> None:
    in_business(10)
    tender = Tender()
    tender.scores(
        tender.criterion(YEARS, 30, bands=[{"if": "10+ years", "marks": 30}]),
        tender.criterion(METHODOLOGY, 50),
    )
    found = tender.estimate()
    assert points(found) == (37.5, 43.75, 0)  # 30 and 35 of 80
    assert found.score == Decimal("81.25")


def test_above_the_total_but_under_a_criterion_minimum_is_not_shown_as_pass() -> None:
    in_business(10)
    tender = Tender()
    years = tender.criterion(YEARS, 60, bands=[{"if": "10+ years", "marks": 60}])
    plan = replace(tender.criterion(METHODOLOGY, 40), min_score=Decimal(32))
    tender.scores(years, plan, pass_mark=70)
    found = tender.estimate()
    assert found.score == 88
    assert found.gate.status == "PASS"
    assert found.passes is False
    assert found.at_risk == 1
    text = found.as_text()
    assert "would not pass" in text
    assert f"{METHODOLOGY}: 28, minimum 32" in text
    assert "passes by" not in text
    assert "We assume they do" in text


def test_where_the_score_is_only_a_gate_the_result_says_that_price_decides() -> None:
    tender = Tender()
    tender.state("evaluation_method", "LOWEST_EVALUATED")
    tender.scores(tender.criterion(METHODOLOGY, 100), pass_mark=60)
    found = tender.estimate()
    assert found.score_role == "GATE"
    assert "price decides" in found.price


# The mandatory gate ---------------------------------------------------------------------------


def test_an_unanswered_mandatory_item_is_not_confirmed() -> None:
    tender = Tender(TAX, PERMIT)
    tender.scores(tender.criterion(METHODOLOGY, 100))
    found = tender.estimate()
    assert found.gate.status == "NOT_CONFIRMED"
    assert not found.greyed
    assert not found.gate.fixable  # nobody knows yet what there is to fix
    assert "SINGLE_BUSINESS_PERMIT" in found.as_text()


def test_everything_mandatory_met_is_a_pass() -> None:
    tender = Tender()
    tender.scores(tender.criterion(METHODOLOGY, 100))
    gate = tender.estimate().gate
    assert (gate.status, gate.met, gate.total, gate.reasons) == ("PASS", 1, 1, ())


def test_without_mandatory_requirements_the_gate_is_not_confirmed() -> None:
    tender = Tender(TAX | {"stage": "FINANCIAL"})
    tender.scores(tender.criterion(METHODOLOGY, 100))
    assert tender.estimate().gate.status == "NOT_CONFIRMED"


def test_the_reservation_counts_for_the_gate() -> None:
    answer("AGPO_CERT", False)
    tender = Tender(reserved_group="AGPO_YOUTH")
    tender.scores(tender.criterion(METHODOLOGY, 100))
    found = tender.estimate()
    assert found.gate.status == "FAIL"
    assert any("AGPO" in reason for reason in found.gate.reasons)


def test_a_gap_can_be_fixable_or_not() -> None:
    answer("SINGLE_BUSINESS_PERMIT", False)
    answer("TURNOVER_AVG_3Y", None, number_value=45000000)
    fixable, hard = Tender(TAX, PERMIT), Tender(TAX, TURNOVER)
    for tender in (fixable, hard):
        tender.scores(tender.criterion(METHODOLOGY, 100))
    assert fixable.estimate().gate.fixable
    assert not hard.estimate().gate.fixable


# The pass mark, lots and components -----------------------------------------------------------


def test_the_score_is_compared_with_the_pass_mark() -> None:
    tender = Tender()
    tender.scores(tender.criterion(METHODOLOGY, 100), pass_mark=60)
    found = tender.estimate()
    assert found.pass_mark == 60
    assert (found.pass_basis, found.passes) == ("SCORE", True)
    assert "70/100" in found.as_text()
    assert "pass mark 60: passes by 10" in found.as_text()
    tender.state("passmark", 75)
    found = tender.estimate()
    assert found.passes is False
    assert "pass mark 75: would not pass" in found.as_text()


def test_without_a_pass_mark_nothing_is_called_a_pass() -> None:
    tender = Tender()
    tender.scores(tender.criterion(METHODOLOGY, 100))
    found = tender.estimate()
    assert found.passes is None
    assert "pass mark not stated" in found.as_text()


def test_every_lot_gets_its_own_score() -> None:
    answer("ISO_27001", False)
    tender = Tender()
    plan, iso = tender.criterion(METHODOLOGY, 100), tender.criterion(ISO, 100)
    tender.save(ScoringTable((plan,), lot_no="1"), ScoringTable((iso,), lot_no="2"))
    found = {one.lot: one.score for one in estimate(tender.id)}
    assert found == {"1": 70, "2": 0}
    assert TenderScore.objects.filter(tender=tender.row).count() == 2


def test_components_are_added_and_each_has_to_pass() -> None:
    answer("ISO_27001", False)
    tender = Tender()
    passes = tender.passes(60)
    plan, iso = tender.criterion(METHODOLOGY, 100), tender.criterion(ISO, 100)
    tender.save(
        ScoringTable((plan,), component="A", pass_mark=passes),
        ScoringTable((iso,), component="B", pass_mark=passes),
    )
    found = tender.estimate()
    assert found.score == 35
    assert found.passes is False
    assert "Component B, total: 0, minimum 60" in found.as_text()


def test_a_weighted_score_says_how_much_the_technical_part_counts() -> None:
    tender = Tender()
    tender.state("evaluation_method", "QCBS")
    tender.state("weight_technical", 0.8)
    tender.state("weight_financial", 0.2)
    tender.scores(tender.criterion(METHODOLOGY, 100))
    found = tender.estimate()
    assert found.score_role == "RANKS"
    assert found.price == "QCBS 80/20: the technical score counts 80%."
