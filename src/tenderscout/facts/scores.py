"""Keeps `evaluation_table` in step with the chosen facts (FR-073, ADR 0017): the pass mark, the weights,
and whether the score ranks the bids or is only a gate. So an addendum, the data sheet or a person's
choice reaches the tables without reading them again."""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum
from typing import Any

from tenderscout.db.models import EvaluationTable, TenderFact
from tenderscout.facts.choice import plain
from tenderscout.facts.observation import ALL_LOTS, WITH_VALUE

# tender_fact.key. The pass mark there is out of 100, whatever the scale of the table.
PASS_MARK = "passmark"  # noqa: S105 - not a password
METHOD = "evaluation_method"
WEIGHTS = ("weight_technical", "weight_financial")

RANKS, GATE = "RANKS", "GATE"
# `evaluation_method` (§10.4, and the names the analyses use) -> what the technical score does.
_ROLES = {
    "QCBS": RANKS,
    "QBS": RANKS,
    "FBS": RANKS,
    "RATED_CRITERIA_LCC": RANKS,
    "MOST_ADVANTAGEOUS": RANKS,
    "LCS": GATE,
    "LOWEST_EVALUATED": GATE,
    "YES_NO": GATE,
}
_CENT = Decimal("0.01")


class Basis(StrEnum):
    """`evaluation_table.pass_basis`: what the pass mark counts."""

    MARKS = "MARKS"  # the points as published: 40 of 50
    SCORE = "SCORE"  # the scale the marks are converted to: 80 of 100
    ALL_ITEMS = "ALL_ITEMS"  # pass or fail: every item must be met


def percent(table: Any) -> Decimal | None:
    """The pass mark out of 100: 80 of 80 marks is 100, 40 of 50 is 80."""
    by_marks = table.pass_basis == Basis.MARKS
    scale = table.marks_total if by_marks else table.score_total
    if table.pass_value is None or not scale:
        return None
    return (Decimal(table.pass_value) * 100 / Decimal(scale)).quantize(_CENT)


def update_tables(tender_id: int) -> None:
    """Copy the chosen facts to the tender's tables: those of the lot, or else of all lots."""
    tables = list(EvaluationTable.objects.filter(tender_id=tender_id))
    if not tables:
        return
    facts = {
        (fact.key, fact.lot_no): plain(fact)
        for fact in TenderFact.objects.filter(
            tender_id=tender_id,
            is_chosen=True,
            state__in=WITH_VALUE,
            key__in=(PASS_MARK, METHOD, *WEIGHTS),
        )
    }
    for table in tables:
        _update(
            table,
            {
                key: facts.get((key, table.lot_no), facts.get((key, ALL_LOTS)))
                for key in (PASS_MARK, METHOD, *WEIGHTS)
            },
        )


def _update(table: Any, facts: dict[str, Any]) -> None:
    """Writes only what changes."""
    new: dict[str, Any] = {key: _number(facts[key], 1) for key in WEIGHTS}
    new["score_role"] = score_role(facts[METHOD], new["weight_technical"])
    passes = _number(facts[PASS_MARK], 100)
    if passes and table.pass_basis != Basis.ALL_ITEMS and passes != percent(table):
        new["pass_value"] = passes * table.score_total / 100
        new["pass_basis"] = Basis.SCORE
    changed = [key for key, value in new.items() if getattr(table, key) != value]
    for key in changed:
        setattr(table, key, new[key])
    if changed:
        table.save(update_fields=changed)


def _number(value: Any, limit: int) -> Decimal | None:
    """The number; None for a text (different values per table) or one above the limit."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return Decimal(str(value)) if 0 <= value <= limit else None


def score_role(method: Any, weight: Decimal | None) -> str | None:
    """A technical weight means that the score counts in the award, whatever the method's name."""
    if weight:
        return RANKS
    return _ROLES.get(method) if isinstance(method, str) else None
