"""Best chances: the open tenders by Estimated Score, so the team can pick which to bid for (§11.9.2).
The Deadline Board (FR-044) and `/top` (FR-043) show it."""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings
from django.db.models import OuterRef, Subquery
from django.utils import timezone

from tenderscout.db.models import Tender, TenderDecision, TenderScore
from tenderscout.eligibility.gate import Mandatory
from tenderscout.facts import alert_dates
from tenderscout.facts.deadlines import DATE_MISSING
from tenderscout.facts.display import board_text

_NO_DATE = dt.datetime.max.replace(tzinfo=dt.UTC)


@dataclass(frozen=True)
class Chance:
    tender_id: int
    title: str
    lot: str  # the lot with the best score; ALL without lots
    score: Decimal
    star: bool  # at or above `focus_min_score`
    mandatory: str  # PASS; FAIL or NOT_CONFIRMED when the gaps can be closed in time
    passes: bool | None  # the technical pass marks; None when none is stated
    closing: dt.datetime | None
    method: str | None  # the label of config/methods.yaml
    decision: str | None  # the last one; None: undecided

    @property
    def closes(self) -> str:
        return board_text(self.closing) if self.closing else DATE_MISSING


def best_chances() -> list[Chance]:
    """Every open tender that passes the mandatory gate, then those that would after fixes that
    can be had before closing; each group by score, highest first. The scores are those of the
    last `estimate` of each tender."""
    now = timezone.now()
    tenders = Tender.objects.filter(status="OPEN").in_bulk()
    closing = alert_dates(tenders)
    open_ids = [pk for pk in tenders if pk not in closing or closing[pk] > now]
    best: dict[int, TenderScore] = {}
    for row in newest_scores(open_ids):
        if not _is_a_chance(row, closing.get(row.tender_id)):
            continue
        other = best.get(row.tender_id)
        if other is None or _order(row) < _order(other):
            best[row.tender_id] = row
    decisions = dict(
        TenderDecision.objects.filter(tender_id__in=best)
        .order_by("decided_at", "id")
        .values_list("tender_id", "decision")
    )
    found = [
        _chance(tenders[pk], row, closing.get(pk), decisions.get(pk))
        for pk, row in best.items()
    ]
    return sorted(
        found,
        key=lambda c: (
            c.mandatory != Mandatory.PASS,
            -c.score,
            c.closing or _NO_DATE,
            c.tender_id,
        ),
    )


def newest_scores(tender_ids: Iterable[int]) -> Iterable[TenderScore]:
    """The rows of each tender's last run, one per lot."""
    last = TenderScore.objects.filter(tender_id=OuterRef("tender_id"))
    moment = last.order_by("-computed_at").values("computed_at")[:1]
    rows = TenderScore.objects.filter(tender_id__in=list(tender_ids))
    return rows.filter(computed_at=Subquery(moment)).order_by("tender_id", "lot")


def _is_a_chance(row: TenderScore, closing: dt.datetime | None) -> bool:
    if row.technical_estimate is None:
        return False
    if row.mandatory_status == Mandatory.PASS:
        return True
    gate = (row.breakdown or {}).get("gate", {})
    if closing is None or not gate.get("fixable"):
        return False
    days_left = (timezone.localdate(closing) - timezone.localdate()).days
    return bool(gate["fix_days"] <= days_left)


def _order(row: TenderScore) -> tuple[bool, Decimal]:
    score = row.technical_estimate or Decimal(0)
    return row.mandatory_status != Mandatory.PASS, -score


def _chance(
    tender: Tender, row: TenderScore, closing: dt.datetime | None, decision: str | None
) -> Chance:
    config = settings.TENDERSCOUT_CONFIG
    focus = config.settings.estimated_score.focus_min_score
    method = config.methods.methods.get(tender.method_code)
    score = row.technical_estimate or Decimal(0)
    return Chance(
        tender_id=tender.pk,
        title=tender.title,
        lot=row.lot,
        score=score,
        star=focus is not None and score >= focus,
        mandatory=row.mandatory_status or Mandatory.NOT_CONFIRMED,
        passes=(row.breakdown or {}).get("passes"),
        closing=closing,
        method=method.label if method else None,
        decision=decision,
    )
