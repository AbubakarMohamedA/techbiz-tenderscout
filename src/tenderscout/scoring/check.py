"""Compares a bid's marks with every pass mark: of the total, the lot, the table and each criterion
(§7.1). Everything is compared on the score scale, where the criterion minimums are."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from tenderscout.db.models import EvaluationTable
from tenderscout.facts.observation import ALL_LOTS
from tenderscout.facts.scores import Basis, percent
from tenderscout.scoring.store import table_name
from tenderscout.scoring.tables import HUNDRED

MINIMUMS_NOTE = (
    "The documents do not say whether evaluators enforce the minimum of each criterion. "
    "We assume they do."
)


@dataclass(frozen=True)
class Threshold:
    """The pass mark of a table in each form."""

    marks: Decimal  # 40 of `marks_total` 50
    score: Decimal  # 80 of the table's score scale
    percent: Decimal  # 80 of 100
    marks_total: Decimal


@dataclass(frozen=True)
class Shortfall:
    """One minimum that is not met, on the score scale. `criterion` is None for the total. An item
    of a pass or fail table needs 1 and got 0."""

    lot_no: str
    component: str | None
    criterion: str | None
    got: Decimal
    needed: Decimal
    is_item: bool = False

    @property
    def text(self) -> str:
        where = ", ".join(
            part
            for part in (
                table_name(self.lot_no, self.component),
                self.criterion or "total",
            )
            if part
        )
        where = where[:1].upper() + where[1:]
        if self.is_item:
            return f"{where}: not met"
        return f"{where}: {_plain(self.got)}, minimum {_plain(self.needed)}"


@dataclass(frozen=True)
class Result:
    shortfalls: tuple[Shortfall, ...]
    pass_mark_missing: bool  # a table does not say what is enough
    note: str | None  # what we assumed; show it with the result

    @property
    def passed(self) -> bool:
        return not self.shortfalls and not self.pass_mark_missing


def threshold(table: Any) -> Threshold | None:
    """The pass mark of an `evaluation_table` row; None without one, or if it is pass or fail."""
    share = percent(table)
    if share is None:
        return None
    return Threshold(
        marks=share * table.marks_total / 100,
        score=share * table.score_total / 100,
        percent=share,
        marks_total=table.marks_total,
    )


def pass_mark_text(table: Any) -> str:
    """For the e-mail and the board: 80% (40 of 50 marks)."""
    if table.pass_basis == Basis.ALL_ITEMS:
        return "every item must be met"
    limit = threshold(table)
    if limit is None:
        return "not stated"
    text = (
        f"{_plain(limit.percent)}% "
        f"({_plain(limit.marks)} of {_plain(limit.marks_total)} marks)"
    )
    return f"{text}: every mark is needed" if limit.percent == HUNDRED else text


def check_bid(
    tender_id: int, marks: Mapping[int, Decimal | bool], *, lot_no: str = ALL_LOTS
) -> Result:
    """`marks` gives the marks, as published, of every `evaluation_criterion` id of this lot and of
    the tables for all lots; True or False for the items of a pass or fail table."""
    tables = list(
        EvaluationTable.objects.filter(
            tender_id=tender_id, lot_no__in={lot_no, ALL_LOTS}
        )
        .order_by("id")
        .prefetch_related("evaluationcriterion_set")
    )
    if not tables:
        raise ValueError("this tender has no scoring table for this lot")
    criteria = [c for table in tables for c in table.evaluationcriterion_set.all()]
    return Result(
        tuple(s for table in tables for s in _shortfalls(table, marks)),
        pass_mark_missing=any(t.pass_basis is None for t in tables),
        note=MINIMUMS_NOTE if any(c.min_score for c in criteria) else None,
    )


def _shortfalls(table: Any, marks: Mapping[int, Decimal | bool]) -> list[Shortfall]:
    items = table.pass_basis == Basis.ALL_ITEMS
    place = (table.lot_no, table.component)
    found: list[Shortfall] = []
    total = Decimal(0)
    for row in sorted(table.evaluationcriterion_set.all(), key=lambda c: c.pk):
        if row.pk not in marks:
            raise ValueError(f"no marks for {row.criterion}")
        got = Decimal(marks[row.pk])
        if items:
            if not got:
                found.append(Shortfall(*place, row.criterion, got, Decimal(1), True))
            continue
        if not 0 <= got <= row.max_marks:
            raise ValueError(f"{row.criterion}: marks outside 0 to {row.max_marks}")
        total += got
        score = got * table.score_total / table.marks_total
        if row.min_score is not None and score < row.min_score:
            found.append(Shortfall(*place, row.criterion, score, row.min_score))
    limit = None if items else threshold(table)
    if limit is not None:
        score = total * table.score_total / table.marks_total
        if score < limit.score:
            found.append(Shortfall(*place, None, score, limit.score))
    return found


def _plain(number: Decimal) -> str:
    """Without zeros at the end: 80, 97.5."""
    return f"{round(number, 2).normalize():f}"
