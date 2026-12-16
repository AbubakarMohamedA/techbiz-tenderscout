"""Scoring tables per lot and component, their pass marks, and what the score is for (§7.1, §11.9)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from tenderscout.db.models import (
    AuditLog,
    EvaluationTable,
    SourceCitation,
    Tender,
    TenderFact,
)
from tenderscout.facts import Observation, Quote, SourceKind, confirm, save_facts
from tenderscout.scoring import (
    Basis,
    Criterion,
    PassMark,
    ScoringTable,
    pass_mark_text,
    threshold,
)
from tests.facts.tenders import TenderInTest
from tests.scoring.tenders import ScoredTender, golden_tender, t03

pytestmark = [pytest.mark.fr("FR-073"), pytest.mark.django_db]
K = SourceKind


def _limit(table: Any) -> tuple[Any, ...]:
    found = threshold(table)
    assert found is not None
    return found.marks, found.score, found.percent


def test_t01_gives_one_table_per_lot() -> None:
    tender = golden_tender("T01", Basis.SCORE)
    tables = tender.tables()
    assert [t.lot_no for t in tables] == ["1", "2", "3"]
    for table in tables:
        assert (table.marks_total, table.score_total) == (100, 100)
        assert _limit(table) == (70, 70, 70)
        assert sum(c.max_marks for c in tender.criteria(table)) == 100
    assert [len(tender.criteria(t)) for t in tables] == [34, 33, 34]
    assert Tender.objects.get(pk=tender.id).passmark == 70  # the same for every lot


def test_the_pass_mark_of_t04_is_all_of_its_80_marks() -> None:
    [table] = golden_tender("T04", Basis.MARKS).tables()
    assert (table.marks_total, table.pass_value, table.pass_basis) == (80, 80, "MARKS")
    assert _limit(table) == (80, 100, 100)
    assert pass_mark_text(table) == "100% (80 of 80 marks): every mark is needed"
    tender = Tender.objects.get(pk=table.tender_id)
    assert tender.passmark == 100  # out of 100, like the estimated score


@pytest.mark.parametrize(
    ("tid", "basis", "role"),
    [
        ("T01", Basis.SCORE, "RANKS"),
        ("T02", Basis.MARKS, "RANKS"),
        ("T04", Basis.MARKS, "RANKS"),
        ("T06", Basis.MARKS, "GATE"),
        ("T09", Basis.SCORE, "GATE"),
    ],
)
def test_the_score_ranks_bids_or_is_only_a_gate(
    tid: str, basis: Basis, role: str
) -> None:
    tables = golden_tender(tid, basis).tables()
    assert tables
    assert {t.score_role for t in tables} == {role}
    weights = {(t.weight_technical, t.weight_financial) for t in tables}
    ranked = (Decimal("0.8"), Decimal("0.2"))
    assert weights == {ranked if role == "RANKS" else (None, None)}


def test_the_marks_in_the_list_of_contents_of_t03_are_not_used() -> None:
    tender, listed, pass_or_fail, _ = t03()
    assert tender.save(ScoringTable(tuple(listed)), pass_or_fail)
    [table] = tender.tables()
    assert (table.pass_basis, table.marks_total, table.pass_value) == (
        "ALL_ITEMS",
        None,
        None,
    )
    assert pass_mark_text(table) == "every item must be met"
    assert Tender.objects.get(pk=tender.id).passmark is None


def test_marks_that_the_evaluation_section_of_t03_cancels_are_not_used() -> None:
    tender, _, pass_or_fail, not_used = t03()
    body = tender.table(60, 40, cancelled=not_used)
    assert tender.save(body, pass_or_fail)
    assert [t.pass_basis for t in tender.tables()] == ["ALL_ITEMS"]
    tender = ScoredTender()
    cancelled = tender.table(60, 40, cancelled=tender.quote("a", "Marks are not used"))
    assert not tender.save(cancelled)
    assert tender.tables() == []
    details = AuditLog.objects.latest("id").details
    assert details is not None
    assert (details["stored"], details["unused"]) == (0, 1)


def test_a_dotted_line_outside_a_list_of_contents_does_not_hide_a_real_row() -> None:
    tender = ScoredTender()
    text = "Experience of the firm 60 marks"
    tender.quote("a", f"{text} ........ 12", page=2)
    real = tender.quote("a", f"{text} for three projects", page=40)
    assert tender.save(ScoringTable((Criterion(text, real, max_marks=Decimal(60)),)))


def test_every_criterion_has_its_citation() -> None:
    tender = ScoredTender()
    table = tender.table(60, 40)
    wrong = Criterion(
        "Staff", Quote(table.criteria[0].quote.document_id, "Not there", 1)
    )
    assert tender.save(table, ScoringTable((wrong,), lot_no="2", all_items=True))
    found = {
        c.criterion.criterion: (c.snippet, c.match)
        for c in SourceCitation.objects.filter(criterion__table__tender=tender.row)
    }
    assert found == {
        "Criterion 1": ("Criterion 1 60", "EXACT"),
        "Criterion 2": ("Criterion 2 40", "EXACT"),
        "Staff": ("Not there", "NOT_FOUND"),
    }


def test_a_stronger_source_replaces_the_tables_and_a_weaker_one_does_not() -> None:
    tender = ScoredTender()

    def read(source: SourceKind, marks: int) -> bool:
        quote = tender.quote(str(source), f"Experience {marks}")
        row = Criterion("Experience", quote, max_marks=Decimal(marks))
        return tender.save(ScoringTable((row,)), source=source)

    assert read(K.TOR, 100)
    assert read(K.MARK_SCORE, 50)
    assert not read(K.SECTION_III, 60)
    assert [t.marks_total for t in tender.tables()] == [50]
    assert read(K.ADDENDUM, 40)
    assert not read(K.MARK_SCORE, 50)
    assert [t.marks_total for t in tender.tables()] == [40]


def test_disagreeing_totals_become_a_question() -> None:
    tender = ScoredTender()
    assert tender.save(tender.table(60, 40, pass_mark=tender.passes(70)))
    quote = tender.quote("workbook", "Experience 50")
    row = Criterion("Experience", quote, max_marks=Decimal(50))
    passes = PassMark(Decimal(80), Basis.SCORE, quote)
    assert tender.save(ScoringTable((row,), pass_mark=passes), source=K.MARK_SCORE)
    texts = tender.questions()
    assert any("total of the scoring table" in t and "100" in t for t in texts)
    assert any("pass mark" in t and "80" in t and "70" in t for t in texts)


def test_reading_again_replaces_lots_that_were_missed() -> None:
    tender = ScoredTender()
    assert tender.save(tender.table(100))
    assert tender.save(tender.table(100, lot_no="1"), tender.table(100, lot_no="2"))
    assert [t.lot_no for t in tender.tables()] == ["1", "2"]


def test_an_addendum_that_changes_only_the_pass_mark_reaches_the_table() -> None:
    tender = ScoredTender()
    assert tender.save(tender.table(50, pass_mark=tender.passes(40, Basis.MARKS)))
    tender.state("passmark", 70, K.ADDENDUM)
    [table] = tender.tables()
    assert (table.pass_value, table.pass_basis) == (70, "SCORE")
    assert _limit(table) == (35, 70, 70)


def test_a_pass_mark_stated_elsewhere_is_used_and_a_lot_can_have_its_own() -> None:
    tender = ScoredTender()
    tender.state("passmark", 70, K.TDS)
    assert tender.save(tender.table(100, lot_no="1"), tender.table(100, lot_no="2"))
    assert [t.pass_value for t in tender.tables()] == [70, 70]
    quote = tender.quote("addendum", "Lot 2: 75")
    lot_2 = Observation("passmark", K.ADDENDUM, 75, quote=quote, lot_no="2")
    save_facts(tender.id, [lot_2])
    assert [t.pass_value for t in tender.tables()] == [70, 75]


def test_a_persons_choice_of_the_pass_mark_reaches_the_table() -> None:
    tender = ScoredTender()
    assert tender.save(tender.table(100, pass_mark=tender.passes(70)))
    tender.state("passmark", 75, K.TDS)
    assert [t.pass_value for t in tender.tables()] == [70]
    fact = TenderFact.objects.get(tender=tender.row, key="passmark", source_kind="TDS")
    confirm(fact.pk, by="Bid Manager")
    assert [t.pass_value for t in tender.tables()] == [75]


def test_different_pass_marks_are_kept_per_table() -> None:
    tender = ScoredTender()
    assert tender.save(
        tender.table(100, component="A", pass_mark=tender.passes(70)),
        tender.table(100, component="B", pass_mark=tender.passes(80)),
    )
    assert [t.pass_value for t in tender.tables()] == [70, 80]
    row: Any = Tender.objects.get(pk=tender.id)
    assert row.passmark is None  # no single number
    assert tender.chosen("passmark").value == "Component A: 70, Component B: 80"


def test_lots_that_are_marked_in_different_ways_are_told_apart() -> None:
    tender = ScoredTender()
    item = ScoringTable((tender.criterion("Support"),), lot_no="3", all_items=True)
    assert tender.save(
        tender.table(50, lot_no="1", pass_mark=tender.passes(40, Basis.MARKS)),
        tender.table(100, lot_no="2"),
        item,
    )
    assert tender.chosen("passmark").value == (
        "Lot 1: 80, Lot 2: not stated, Lot 3: every item"
    )
    assert [pass_mark_text(t) for t in tender.tables()] == [
        "80% (40 of 50 marks)",
        "not stated",
        "every item must be met",
    ]


def test_a_table_without_a_pass_mark_asks_for_it() -> None:
    tender = ScoredTender()
    assert tender.save(tender.table(100))
    [table] = tender.tables()
    assert (table.pass_value, table.pass_basis, table.score_role) == (None, None, None)
    assert threshold(table) is None
    assert pass_mark_text(table) == "not stated"
    assert "The documents do not state the pass mark. What is it?" in tender.questions()


def test_marks_that_do_not_add_up_are_kept_and_recorded() -> None:
    tender = ScoredTender()
    assert tender.save(tender.table(60, 30, marks_total=Decimal(100)))
    assert [t.marks_total for t in tender.tables()] == [100]
    details = AuditLog.objects.latest("id").details
    assert details is not None
    assert details["sum_differs"] == ["100"]


@pytest.mark.parametrize(
    ("method", "role"),
    [("LCS", "GATE"), ("YES_NO", "GATE"), ("QCBS", "RANKS"), ("SCORED", None)],
)
def test_the_role_without_weights_comes_from_the_method(
    method: str, role: str | None
) -> None:
    tender = ScoredTender()
    tender.state("evaluation_method", method)
    assert tender.save(tender.table(100))
    assert [t.score_role for t in tender.tables()] == [role]


def test_weights_that_are_no_shares_are_not_copied() -> None:
    tender = ScoredTender()
    assert tender.save(tender.table(100))
    tender.state("weight_technical", 80)
    assert [(t.weight_technical, t.score_role) for t in tender.tables()] == [
        (None, None)
    ]


def test_a_quote_of_another_tender_is_refused() -> None:
    other = TenderInTest().quote("a", "Experience 100")
    row = Criterion("Experience", other, max_marks=Decimal(100))
    with pytest.raises(ValueError, match="another tender"):
        ScoredTender().save(ScoringTable((row,)))
    assert not EvaluationTable.objects.exists()


def test_a_table_that_makes_no_sense_is_refused() -> None:
    quote = Quote(1, "x")
    row = Criterion("a", quote, max_marks=Decimal(50))

    def limit(value: int, basis: Basis) -> PassMark:
        return PassMark(Decimal(value), basis, quote)

    for criteria, values in (
        ((), {}),
        ((Criterion("a", quote),), {}),
        ((row,), {"pass_mark": limit(60, Basis.MARKS)}),
        ((row,), {"pass_mark": limit(101, Basis.SCORE)}),
        ((row,), {"pass_mark": limit(1, Basis.ALL_ITEMS)}),
        ((row,), {"all_items": True, "pass_mark": limit(1, Basis.MARKS)}),
        ((row,), {"score_total": Decimal(0)}),
    ):
        with pytest.raises(ValueError, match=r"table|marks|total"):
            ScoringTable(criteria, **values)
