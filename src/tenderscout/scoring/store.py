"""Saves the scoring tables of one source, if that source is the strongest that has any.

Which one that is, the facts decide (§7.1 "Scoring and pass marks"): every source's total and pass
mark become facts, so a disagreement is a question, and the source of the chosen `marks_total` is
the one whose tables are stored."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from decimal import Decimal
from typing import Any

from django.db import transaction

from tenderscout.audit import SYSTEM, Action, record
from tenderscout.db.models import (
    Document,
    EvaluationCriterion,
    EvaluationTable,
    SourceCitation,
    Tender,
    TenderFact,
)
from tenderscout.documents.quotes import find_quote, is_contents_entry
from tenderscout.facts import Observation, Quote, SourceKind, save_facts
from tenderscout.facts.observation import ALL_LOTS
from tenderscout.facts.scores import PASS_MARK, Basis, update_tables
from tenderscout.scoring.tables import Criterion, ScoringTable

MARKS_TOTAL = "marks_total"
NO_MARKS = "no marks, every item must be met"


def save_tables(
    tender_id: int, source: SourceKind, tables: Iterable[ScoringTable]
) -> bool:
    """Save all the tables that this source gives; return whether they are the tender's tables now.

    The documents must have been processed. Give every table of the source in one call: they replace
    what was read before. A table that the tender cancels, or that is only in a list of contents, is
    not used. Weights and evaluation method are facts: save them with `save_facts`."""
    given = list(tables)
    with transaction.atomic():
        Tender.objects.select_for_update().get(pk=tender_id)
        _check_documents(tender_id, given)
        used = [table for table in given if _is_used(table)]
        stored = False
        if used:
            save_facts(tender_id, _facts(source, used))
            stored = _is_strongest(tender_id, source, used)
        if stored:
            EvaluationTable.objects.filter(tender_id=tender_id).delete()
            for table in used:
                _create(tender_id, table)
            update_tables(tender_id)
        record(
            Action.EXTRACTION,
            actor=SYSTEM,
            entity="tender",
            entity_id=tender_id,
            details={
                "what": "scoring tables",
                "source": source,
                "stored": len(used) if stored else 0,
                "unused": len(given) - len(used),
                "sum_differs": [
                    _text(t.marks)
                    for t in used
                    if not t.all_items and t.marks != t.sum_of_marks
                ],
            },
        )
    return stored


def table_name(lot_no: str, component: str | None) -> str:
    """Lot 2, component A."""
    parts = [f"lot {lot_no}"] if lot_no != ALL_LOTS else []
    parts += [f"component {component}"] if component else []
    name = ", ".join(parts)
    return name[:1].upper() + name[1:]


def _check_documents(tender_id: int, tables: Sequence[ScoringTable]) -> None:
    ids = {c.quote.document_id for table in tables for c in table.criteria}
    ids |= {t.pass_mark.quote.document_id for t in tables if t.pass_mark}
    ids |= {t.cancelled.document_id for t in tables if t.cancelled}
    if Document.objects.filter(pk__in=ids, tender_id=tender_id).count() != len(ids):
        raise ValueError("a quote is from a document of another tender, or of none")


def _is_used(table: ScoringTable) -> bool:
    """A table counts only if the evaluation section applies it (T03)."""
    return table.cancelled is None and not all(
        quote.page is not None
        and is_contents_entry(quote.document_id, quote.snippet, quote.page)
        for quote in (c.quote for c in table.criteria)
    )


# Facts


def _facts(source: SourceKind, tables: Sequence[ScoringTable]) -> list[Observation]:
    """The total and the pass mark, one fact each for the whole tender."""
    anchor = tables[0].criteria[0].quote
    lots = {t.lot_no for t in tables}
    marks: Any = _per_table(tables, lambda t: NO_MARKS if t.all_items else t.marks)
    if len(lots) == 1 and not any(t.all_items for t in tables):
        marks = _json(sum((t.marks for t in tables), Decimal(0)))
    total = Observation(MARKS_TOTAL, source, marks, quote=anchor)
    stated = next((t.pass_mark for t in tables if t.pass_mark), None)
    if stated is None:
        if any(t.all_items for t in tables):
            passes = Observation(
                PASS_MARK, source, "every item must be met", quote=anchor
            )
        else:
            passes = Observation(PASS_MARK, source, quote=anchor)  # not stated
        return [total, passes]
    value = _per_table(tables, _pass_value)
    converted = not isinstance(value, str) and value != _json(stated.value)
    return [
        total,
        Observation(
            PASS_MARK,
            stated.source or source,
            value,
            quote=stated.quote,
            rule="pass mark x 100 / total of its scale" if converted else None,
        ),
    ]


def _pass_value(table: ScoringTable) -> Decimal | str:
    if table.all_items:
        return "every item"
    if table.pass_mark is None:
        return "not stated"
    by_marks = table.pass_mark.basis is Basis.MARKS
    scale = table.marks if by_marks else table.score_total
    return (table.pass_mark.value * 100 / scale).quantize(Decimal("0.01"))


def _per_table(
    tables: Sequence[ScoringTable], value: Callable[[ScoringTable], Decimal | str]
) -> int | float | str:
    """The value if all tables have the same, else a text that gives each."""
    values = [value(t) for t in tables]
    if len(set(values)) == 1:
        return _json(values[0])
    return ", ".join(
        f"{table_name(t.lot_no, t.component) or 'Table'}: {_text(v)}"
        for t, v in zip(tables, values, strict=True)
    )


def _json(value: Decimal | str) -> int | float | str:
    if isinstance(value, str):
        return value
    return int(value) if value == value.to_integral_value() else float(value)


def _text(value: Decimal | str) -> str:
    return str(_json(value))


def _is_strongest(
    tender_id: int, source: SourceKind, tables: Sequence[ScoringTable]
) -> bool:
    return TenderFact.objects.filter(
        tender_id=tender_id,
        key=MARKS_TOTAL,
        lot_no=ALL_LOTS,
        is_chosen=True,
        source_kind=source,
        sourcecitation__document_id=tables[0].criteria[0].quote.document_id,
    ).exists()


# Rows


def _create(tender_id: int, table: ScoringTable) -> None:
    passes = table.pass_mark
    basis = Basis.ALL_ITEMS if table.all_items else passes and passes.basis
    row = EvaluationTable.objects.create(
        tender_id=tender_id,
        lot_no=table.lot_no,
        component=table.component,
        marks_total=None if table.all_items else table.marks,
        score_total=None if table.all_items else table.score_total,
        pass_value=passes.value if passes else None,
        pass_basis=basis,
    )
    for criterion in table.criteria:
        _create_criterion(row, criterion)


def _create_criterion(table: Any, criterion: Criterion) -> None:
    row = EvaluationCriterion.objects.create(
        table=table,
        code=criterion.code,
        criterion=criterion.text,
        max_marks=criterion.max_marks,
        min_score=criterion.min_score,
        bands=criterion.bands,
        is_objective=criterion.is_objective,
    )
    quote: Quote = criterion.quote
    SourceCitation.objects.create(
        criterion=row,
        document_id=quote.document_id,
        page=quote.page,
        sheet=quote.sheet,
        snippet=quote.snippet,
        match=find_quote(
            quote.document_id, quote.snippet, page=quote.page, sheet=quote.sheet
        ),
    )
