"""The Estimated Score in words: what the team must not misread (§11.9.1, §11.9.4)."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import pytest

from tenderscout.eligibility import best_chances
from tenderscout.eligibility.score_text import shown
from tests.eligibility.asking import TAX, TURNOVER, answer, in_days
from tests.eligibility.scored import METHODOLOGY, Tender

pytestmark = pytest.mark.fr("FR-030")


@pytest.mark.parametrize(
    ("score", "pass_mark", "expected"),
    [
        ("69.5", None, "70/100"),
        ("69.99", 70, "69/100"),  # it does not pass, so it must not look as if it did
        ("70", 70, "70/100"),
        ("83.5", 70, "84/100"),
    ],
)
def test_a_score_under_the_pass_mark_is_not_rounded_up_to_it(
    score: str, pass_mark: int | None, expected: str
) -> None:
    limit = None if pass_mark is None else Decimal(pass_mark)
    assert shown(Decimal(score), limit) == expected


@pytest.mark.django_db
def test_a_gap_that_cannot_be_closed_in_time_is_said() -> None:
    answer("TURNOVER_AVG_3Y", None, number_value=45000000)
    tender = Tender(TAX, TURNOVER)
    tender.scores(tender.criterion(METHODOLOGY, 100))
    text = tender.estimate().as_text()
    assert "not all of it can be in time" in text
    assert "45" not in text  # our figure is never written down


@pytest.mark.django_db
def test_a_paper_to_renew_before_closing_is_not_confirmed_but_still_a_chance() -> None:
    tender = Tender()
    answer("TAX_COMPLIANCE", valid_until=in_days(5))  # the tender closes in 20 days
    tender.scores(tender.criterion(METHODOLOGY, 100))
    found = tender.estimate()
    assert (found.gate.status, found.gate.fixable) == ("NOT_CONFIRMED", True)
    assert "To confirm before closing:" in found.as_text()
    assert [c.mandatory for c in best_chances()] == ["NOT_CONFIRMED"]


@pytest.mark.django_db
def test_minimums_without_a_total_pass_mark_are_still_compared() -> None:
    tender = Tender()
    plan = replace(tender.criterion(METHODOLOGY, 100), min_score=Decimal(60))
    tender.scores(plan)
    found = tender.estimate()
    assert found.pass_mark is None
    assert "passes by" not in found.as_text()


@pytest.mark.django_db
def test_a_table_that_was_not_read_is_no_chance() -> None:
    Tender(passmark=Decimal(70)).estimate()
    assert best_chances() == []
