"""The Estimated Score of a tender: how evaluators would mark us, out of 100 (§11.9.1, ADR 0028)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from tenderscout import audit
from tenderscout.db.models import EligibilityAssessment, TenderScore
from tenderscout.eligibility.gate import Gate, Mandatory, gate_of
from tenderscout.eligibility.marking import Kind, Mark, mark
from tenderscout.eligibility.outcome import Status
from tenderscout.eligibility.score_table import (
    ScoreBasis,
    ScoreTable,
    lots_of,
    score_table,
    yes_no_item,
)
from tenderscout.eligibility.store import Examined, examine
from tenderscout.eligibility.verdict import ALL_LOTS
from tenderscout.scoring import Result, check_bid

_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)
_ZERO = Decimal(0)


@dataclass(frozen=True)
class AssumedShare:
    """The share of the points that a criterion gets when evaluators judge it."""

    pct: int
    by: str | None = None  # the role that set it for this tender; None: the setting


@dataclass(frozen=True)
class Estimate:
    """Of one lot. Points are out of 100; `marks` are the tender's own."""

    lot: str
    gate: Gate
    table: ScoreTable
    marks: tuple[Mark, ...]
    share: AssumedShare
    score: Decimal | None
    certain: Decimal = _ZERO
    assumed: Decimal = _ZERO
    waiting: Decimal = _ZERO
    # Whether the marks meet every minimum; None when the tender does not say what is enough.
    passes: bool | None = None
    shortfalls: tuple[str, ...] = ()
    at_risk: int = 0  # criteria below their own minimum
    notes: tuple[str, ...] = ()

    @property
    def basis(self) -> ScoreBasis | None:
        return self.table.basis

    @property
    def pass_mark(self) -> Decimal | None:
        return self.table.pass_mark

    @property
    def pass_basis(self) -> str | None:
        return self.table.pass_basis

    @property
    def score_role(self) -> str | None:
        return self.table.award.role

    @property
    def price(self) -> str:
        """The financial stage is not estimated: it depends on the others' prices (step 4)."""
        return self.table.award.text

    @property
    def greyed(self) -> bool:
        """We would be disqualified, so the score is only what it would be after the fix."""
        return self.gate.status is Mandatory.FAIL

    def as_text(self) -> str:
        """Plain text. Escape it before use in HTML: it quotes the tender's own words."""
        from tenderscout.eligibility.score_text import as_text

        return as_text(self)


def estimate(tender_id: int) -> list[Estimate]:
    """One per lot. Call after the requirements and scoring tables are saved, and again when they,
    the register, the profiles, the portfolio or the closing date change. It makes the verdict
    too (`assess`). The same score again stores nothing."""
    with transaction.atomic():
        return _estimate(tender_id, _share_of(tender_id), actor=audit.SYSTEM)


def set_assumed_share(tender_id: int, pct: int | None, *, by: str) -> list[Estimate]:
    """The Bid Manager's own share for one tender; None goes back to the setting. `by` is a role,
    never a name. The caller has checked who may do this."""
    if pct is not None and not 0 <= pct <= _HUNDRED:
        raise ValueError("the assumed share is a percentage from 0 to 100")
    share = AssumedShare(_default_pct()) if pct is None else AssumedShare(pct, by)
    with transaction.atomic():
        return _estimate(tender_id, share, actor=by)


def _estimate(tender_id: int, share: AssumedShare, *, actor: str) -> list[Estimate]:
    examined = examine(tender_id)
    found = [_of_lot(examined, lot, share) for lot in lots_of(examined)]
    _store(examined, found, actor)
    return found


def _of_lot(examined: Examined, lot: str, share: AssumedShare) -> Estimate:
    gate = gate_of(examined.case, lot)
    table = score_table(examined, lot)
    if table.basis is None:
        return Estimate(lot, gate, table, (), share, None, notes=table.notes)
    marks = _marks(examined, table, share)
    # An item without marks beside a scoring table earns none.
    counted = [m for m in marks if _earns(m, table)]
    certain, assumed = (
        _points(counted, kind, table) for kind in (Kind.CERTAIN, Kind.ASSUMED)
    )
    score = min(certain + assumed, _HUNDRED).quantize(_CENT)
    certain = min(certain, _HUNDRED).quantize(_CENT)
    waits = sum((m.item.max_marks for m in counted if m.kind is Kind.WAITING), _ZERO)
    result = _checked(examined, table, marks, lot)
    passes = None if result is None or result.pass_mark_missing else result.passed
    if result is None and table.pass_mark is not None:
        passes = certain + assumed >= table.pass_mark
    shortfalls = result.shortfalls if result else ()
    note = result.note if result else None
    return Estimate(
        lot,
        gate,
        table,
        marks,
        share,
        score,
        certain,
        score - certain,  # so that the parts add up as they are shown
        (waits * 100 / table.total).quantize(_CENT),
        passes,
        tuple(one.text for one in shortfalls),
        sum(one.criterion is not None and not one.is_item for one in shortfalls),
        table.notes + ((note,) if note else ()),
    )


def _marks(
    examined: Examined, table: ScoreTable, share: AssumedShare
) -> tuple[Mark, ...]:
    """Where every item is yes or no, what we write for the bid is a yes: no share of it."""
    pct = share.pct if table.basis is ScoreBasis.TENDER_TABLE else 100
    given = [mark(item, examined.recorded, pct) for item in table.items]
    for match in table.matched:
        item, outcome = yes_no_item(match), match.outcome
        kind = Kind.WAITING if outcome.status is Status.UNKNOWN else Kind.CERTAIN
        met = item.max_marks if outcome.status is Status.MET else _ZERO
        given.append(Mark(item, kind, met, outcome.text))
    return tuple(given)


def _earns(one: Mark, table: ScoreTable) -> bool:
    return table.basis is ScoreBasis.YES_NO_SHARE or not one.item.is_item


def _points(marks: Sequence[Mark], kind: Kind, table: ScoreTable) -> Decimal:
    """Out of 100, whatever the total of the table is."""
    return sum((m.marks for m in marks if m.kind is kind), _ZERO) * 100 / table.total


def _checked(
    examined: Examined, table: ScoreTable, marks: Sequence[Mark], lot: str
) -> Result | None:
    """The marks against every minimum of the tables: total, component and criterion (§7.1)."""
    if not table.has_tables:
        return None
    given = {
        m.item.criterion_id: m.marks > 0 if m.item.is_item else m.marks
        for m in marks
        if m.item.criterion_id is not None
    }
    return check_bid(examined.tender.pk, given, lot_no=lot)


# Stored ----------------------------------------------------------------------------------------


def newest(tender_id: int) -> list[TenderScore]:
    """The rows of the last run, one per lot. Every run stores all lots at one moment."""
    rows = TenderScore.objects.filter(tender_id=tender_id).order_by("-computed_at")
    last = rows.first()
    return (
        list(rows.filter(computed_at=last.computed_at).order_by("lot")) if last else []
    )


def _default_pct() -> int:
    pct: int = settings.TENDERSCOUT_CONFIG.settings.estimated_score.score_subjective_assumed_pct
    return pct


def _share_of(tender_id: int) -> AssumedShare:
    """What a person set for this tender stays until a person changes it."""
    for row in newest(tender_id):
        saved = (row.breakdown or {}).get("assumed_share", {})
        if saved.get("by"):
            return AssumedShare(saved["pct"], saved["by"])
    return AssumedShare(_default_pct())


def _store(examined: Examined, found: Sequence[Estimate], actor: str) -> None:
    tender_id = examined.tender.pk
    rows = [_columns(one) for one in found]
    if [
        {name: getattr(row, name) for name in rows[0]} for row in newest(tender_id)
    ] != rows:
        now = timezone.now()
        for row in rows:
            TenderScore.objects.create(tender_id=tender_id, computed_at=now, **row)
        audit.record(
            audit.Action.DECISION,
            actor=actor,
            entity="tender_score",
            entity_id=tender_id,
            tender_id=tender_id,
            details={
                "decision": "estimated score",
                "assumed_pct": found[0].share.pct,
                "lots": {
                    one.lot: {"score": one.score, "mandatory": one.gate.status.value}
                    for one in found
                },
            },
        )
    if [one.lot for one in found] == [ALL_LOTS]:
        # The display copy of §7; the score of a lot has no column there.
        EligibilityAssessment.objects.filter(pk=examined.assessment.pk).update(
            technical_est_score=found[0].score
        )


def _columns(one: Estimate) -> dict[str, Any]:
    return {
        "lot": one.lot,
        "mandatory_status": one.gate.status.value,
        "mandatory_met": one.gate.met,
        "mandatory_total": one.gate.total,
        "technical_estimate": one.score,
        "certain_points": one.certain,
        "assumed_points": one.assumed,
        "waiting_points": one.waiting,
        "pass_mark": one.pass_mark,
        "basis": one.basis.value if one.basis else None,
        "score_role": one.score_role,
        "at_risk_criteria": one.at_risk,
        "pass_basis": one.pass_basis,
        "breakdown": {
            "criteria": [_line(m) for m in one.marks],
            "gate": {
                "fixable": one.gate.fixable,
                "fix_days": one.gate.fix_days,
                "reasons": list(one.gate.reasons),
            },
            "passes": one.passes,
            "shortfalls": list(one.shortfalls),
            "assumed_share": {"pct": one.share.pct, "by": one.share.by},
            "price": one.price,
            "notes": list(one.notes),
        },
    }


def _line(one: Mark) -> dict[str, Any]:
    """`max` and `ours` are in the tender's own marks."""
    item = one.item
    return {
        "criterion": item.text,
        "code": item.code,
        "max": float(item.max_marks),
        "ours": float(one.marks),
        "type": one.kind.value,
        "why": one.why,
        "citation_id": item.citation_id,
        "criterion_id": item.criterion_id,
        "requirement_id": item.requirement.pk if item.requirement else None,
    }
