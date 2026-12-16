"""A bid passes only if it meets every pass mark: total, lot, table and criterion (§7.1)."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import pytest

from tenderscout.scoring import Basis, ScoringTable, Shortfall, check_bid
from tests.scoring.tenders import ScoredTender

pytestmark = [pytest.mark.fr("FR-073"), pytest.mark.django_db]


def _scored() -> tuple[ScoredTender, list[int]]:
    """50 marks that become a score of 100: pass 80, and at least 16 and 48 of the criteria."""
    tender = ScoredTender()
    table = tender.table(10, 40, pass_mark=tender.passes(80))
    staff, rest = table.criteria
    criteria = (
        replace(staff, min_score=Decimal(16)),
        replace(rest, min_score=Decimal(48)),
    )
    assert tender.save(replace(table, criteria=criteria))
    [stored] = tender.tables()
    return tender, [c.pk for c in tender.criteria(stored)]


def test_above_the_total_but_under_one_criterion_minimum_fails() -> None:
    tender, (staff, rest) = _scored()
    result = check_bid(tender.id, {staff: Decimal(7), rest: Decimal(40)})  # 94 of 100
    assert not result.passed
    assert result.shortfalls == (
        Shortfall("ALL", None, "Criterion 1", Decimal(14), Decimal(16)),
    )
    assert result.shortfalls[0].text == "Criterion 1: 14, minimum 16"
    assert result.note is not None
    assert "We assume they do" in result.note


def test_exactly_every_minimum_passes_and_under_the_total_fails() -> None:
    tender, (staff, rest) = _scored()
    assert check_bid(tender.id, {staff: Decimal(8), rest: Decimal(32)}).passed
    result = check_bid(tender.id, {staff: Decimal(8), rest: Decimal("31.5")})
    assert [s.text for s in result.shortfalls] == ["Total: 79, minimum 80"]


def test_each_component_has_to_pass() -> None:
    tender = ScoredTender()
    assert tender.save(
        tender.table(100, component="A", pass_mark=tender.passes(70)),
        tender.table(100, component="B", pass_mark=tender.passes(70)),
    )
    a, b = (tender.criteria(t)[0].pk for t in tender.tables())
    result = check_bid(tender.id, {a: Decimal(100), b: Decimal(69)})
    assert [s.text for s in result.shortfalls] == ["Component B, total: 69, minimum 70"]
    assert result.note is None  # no minimum per criterion


def test_a_lot_is_checked_on_its_own_tables_and_the_shared_ones() -> None:
    tender = ScoredTender()
    passes = tender.passes(70)
    assert tender.save(
        tender.table(100, pass_mark=passes),
        tender.table(100, lot_no="1", pass_mark=passes),
        tender.table(100, lot_no="2", pass_mark=passes),
    )
    ids = {t.lot_no: tender.criteria(t)[0].pk for t in tender.tables()}
    marks = {ids["ALL"]: Decimal(80), ids["1"]: Decimal(80), ids["2"]: Decimal(10)}
    assert check_bid(tender.id, marks, lot_no="1").passed
    result = check_bid(tender.id, marks, lot_no="2")
    assert [s.text for s in result.shortfalls] == ["Lot 2, total: 10, minimum 70"]


def test_pass_or_fail_needs_every_item() -> None:
    tender = ScoredTender()
    items = (tender.criterion("Data sheet"), tender.criterion("Support"))
    assert tender.save(ScoringTable(items, all_items=True))
    first, second = (c.pk for c in tender.criteria(tender.tables()[0]))
    assert check_bid(tender.id, {first: True, second: True}).passed
    result = check_bid(tender.id, {first: True, second: False})
    assert [s.text for s in result.shortfalls] == ["Support: not met"]


def test_without_a_pass_mark_a_bid_is_never_called_passed() -> None:
    tender = ScoredTender()
    assert tender.save(tender.table(100))
    [criterion] = tender.criteria(tender.tables()[0])
    result = check_bid(tender.id, {criterion.pk: Decimal(100)})
    assert (result.passed, result.shortfalls, result.pass_mark_missing) == (
        False,
        (),
        True,
    )


def test_marks_that_are_missing_or_too_high_are_refused() -> None:
    tender, (staff, rest) = _scored()
    with pytest.raises(ValueError, match="no marks for Criterion 2"):
        check_bid(tender.id, {staff: Decimal(8)})
    with pytest.raises(ValueError, match="Criterion 1"):
        check_bid(tender.id, {staff: Decimal(11), rest: Decimal(40)})
    with pytest.raises(ValueError, match="no scoring table"):
        check_bid(ScoredTender().id, {})


def test_a_pass_mark_in_marks_is_compared_on_the_score_scale() -> None:
    tender = ScoredTender()
    passes = tender.passes(80, Basis.MARKS)
    assert tender.save(tender.table(50, 30, pass_mark=passes))
    first, second = (c.pk for c in tender.criteria(tender.tables()[0]))
    assert check_bid(tender.id, {first: Decimal(50), second: Decimal(30)}).passed
    result = check_bid(tender.id, {first: Decimal(50), second: Decimal(28)})
    assert [s.text for s in result.shortfalls] == ["Total: 97.5, minimum 100"]
