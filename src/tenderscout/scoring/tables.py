"""What a reader (the workbook reader, the extractor) says it saw: one scoring table of a tender."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from tenderscout.facts import Quote, SourceKind
from tenderscout.facts.observation import ALL_LOTS
from tenderscout.facts.scores import Basis

HUNDRED = Decimal(100)


@dataclass(frozen=True)
class Criterion:
    """`max_marks` as they count towards the table's total: if a group of 50 marks is weighted to 30,
    multiply each by 30/50. `min_score` is on the score scale."""

    text: str
    quote: Quote
    code: str | None = None
    max_marks: Decimal | None = None
    min_score: Decimal | None = None
    bands: list[Mapping[str, Any]] | None = None  # [{"if": "3+ projects", "marks": 10}]
    is_objective: bool | None = None


@dataclass(frozen=True)
class PassMark:
    """Give `source` if it is stated somewhere else than the table, such as in the data sheet."""

    value: Decimal
    basis: Basis
    quote: Quote
    source: SourceKind | None = None


@dataclass(frozen=True)
class ScoringTable:
    """One table of one lot, or one of its components that are scored separately.

    `cancelled` is the passage that says the marks are not used. Such a table is never stored."""

    criteria: tuple[Criterion, ...]
    lot_no: str = ALL_LOTS
    component: str | None = None
    marks_total: Decimal | None = None  # as stated; without it, the sum of the criteria
    score_total: Decimal = HUNDRED
    pass_mark: PassMark | None = None
    all_items: bool = False  # pass or fail, without marks
    cancelled: Quote | None = None

    def __post_init__(self) -> None:
        if not self.criteria:
            raise ValueError("a scoring table needs its criteria")
        if self.all_items:
            if self.pass_mark or self.marks_total:
                raise ValueError("a pass or fail table has no marks")
            return
        if any(not c.max_marks or c.max_marks < 0 for c in self.criteria):
            raise ValueError("every criterion of a table with marks needs its marks")
        if self.marks < 0 or self.score_total <= 0:
            raise ValueError("a total must be more than zero")
        if self.pass_mark:
            by_marks = self.pass_mark.basis is Basis.MARKS
            scale = self.marks if by_marks else self.score_total
            if self.pass_mark.basis is Basis.ALL_ITEMS:
                raise ValueError("a pass mark is in marks or on the score scale")
            if not 0 < self.pass_mark.value <= scale:
                raise ValueError("the pass mark is not on the scale of its table")

    @property
    def marks(self) -> Decimal:
        """The published total, such as 50."""
        return self.marks_total or self.sum_of_marks

    @property
    def sum_of_marks(self) -> Decimal:
        return sum((c.max_marks or Decimal(0) for c in self.criteria), Decimal(0))
