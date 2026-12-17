"""Best chances: the open tenders we would score highest on (§11.9.2)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from django.utils import timezone

from tenderscout.catalogue.store import load_sample, set_lead_time
from tenderscout.db.models import Tender as TenderRow
from tenderscout.db.models import TenderDecision
from tenderscout.eligibility import best_chances, estimate
from tenderscout.scoring import ScoringTable
from tests.eligibility.asking import PERMIT, TAX, TURNOVER, answer
from tests.eligibility.scored import ISO, METHODOLOGY, Tender

pytestmark = [pytest.mark.fr("FR-030"), pytest.mark.django_db]


def scoring(assumed: int, *mandatory: Any, **values: Any) -> int:
    """A tender of which we get 70% of `assumed` points out of 100."""
    answer("ISO_27001", False)
    tender = Tender(*mandatory, **values)
    plan = [tender.criterion(METHODOLOGY, assumed)]
    rest = [tender.criterion(ISO, 100 - assumed)] if assumed < 100 else []
    tender.scores(*plan, *rest)
    tender.estimate()
    return tender.id


def listed() -> list[int]:
    return [chance.tender_id for chance in best_chances()]


def test_best_chances_sorts_pass_tenders_by_score_highest_first() -> None:
    low, high, middle = scoring(20), scoring(100), scoring(60)
    assert listed() == [high, middle, low]
    assert [float(c.score) for c in best_chances()] == [70, 42, 14]


def test_tenders_that_would_pass_after_a_fix_come_after_those_that_pass() -> None:
    answer("SINGLE_BUSINESS_PERMIT", False)
    fixable, passing = scoring(100, TAX, PERMIT), scoring(20)
    assert listed() == [passing, fixable]
    assert [c.mandatory for c in best_chances()] == ["PASS", "FAIL"]


def test_tenders_that_cannot_pass_or_are_not_confirmed_are_left_out() -> None:
    answer("TURNOVER_AVG_3Y", None, number_value=45000000)
    scoring(100, TAX, TURNOVER)  # a hard gap
    scoring(100, TAX, PERMIT)  # nobody has answered
    assert listed() == []


def test_a_fix_that_takes_longer_than_the_days_left_is_no_chance() -> None:
    load_sample()
    set_lead_time("SINGLE_BUSINESS_PERMIT", "2 weeks", by="COMPLIANCE_OFFICER")
    answer("SINGLE_BUSINESS_PERMIT", False)
    tender = scoring(100, TAX, PERMIT)
    assert listed() == [tender]
    closing = timezone.now() + timedelta(days=10)  # the score is not computed again
    TenderRow.objects.filter(pk=tender).update(closing_at=closing)
    assert listed() == []


def test_only_open_tenders_are_listed() -> None:
    scoring(100, status="CANCELLED")
    past = scoring(100)
    TenderRow.objects.filter(pk=past).update(closing_at=timezone.now())
    undated = scoring(100)
    TenderRow.objects.filter(pk=undated).update(closing_at=None)
    assert listed() == [undated]
    [chance] = best_chances()
    assert chance.closes == "date missing"


def test_equal_scores_are_sorted_by_closing_date() -> None:
    late, early = scoring(100), scoring(100)
    soon = timezone.now() + timedelta(days=3)
    TenderRow.objects.filter(pk=early).update(closing_at=soon)
    assert listed() == [early, late]


def test_the_newest_score_counts() -> None:
    tender = scoring(100)
    answer("TAX_COMPLIANCE", False)
    estimate(tender)
    assert [c.mandatory for c in best_chances()] == ["FAIL"]


def test_a_tender_in_lots_is_listed_once_with_its_best_lot() -> None:
    answer("ISO_27001", False)
    tender = Tender()
    plan, iso = tender.criterion(METHODOLOGY, 100), tender.criterion(ISO, 100)
    tender.save(ScoringTable((iso,), lot_no="1"), ScoringTable((plan,), lot_no="2"))
    estimate(tender.id)
    [chance] = best_chances()
    assert chance.lot == "2"
    assert chance.score == 70


def test_a_line_has_the_method_the_decision_and_the_star() -> None:
    tender = scoring(100)
    for decision in ("WATCH", "PURSUE"):
        TenderDecision.objects.create(
            tender_id=tender, decision=decision, decided_by="BID_MANAGER"
        )
    [chance] = best_chances()
    assert (chance.method, chance.decision, chance.star) == ("RFP", "PURSUE", False)
    assert chance.passes is None  # no pass mark


def test_the_star_marks_tenders_at_or_above_the_focus_score() -> None:
    from tenderscout.eligibility import set_assumed_share

    below, at = scoring(100), scoring(100)
    set_assumed_share(below, 79, by="BID_MANAGER")
    set_assumed_share(at, 80, by="BID_MANAGER")
    assert [c.star for c in best_chances()] == [True, False]
