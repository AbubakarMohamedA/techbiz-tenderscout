"""The Score column: the tender's last estimate, or that of its best lot (§11.9.2, §10.6)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings

from tenderscout.db.models import TenderScore
from tenderscout.eligibility.gate import Mandatory
from tenderscout.eligibility.ranking import newest_scores
from tenderscout.eligibility.score_text import shown
from tenderscout.eligibility.verdict import ALL_LOTS
from tenderscout.notify.subject import one_line

NO_SCORE = "—"


@dataclass(frozen=True)
class Score:
    text: str = NO_SCORE
    points: int | None = None  # out of 100, to sort by
    lots: tuple[str, ...] = ()


def read_scores(tender_ids: Iterable[int]) -> dict[int, Score]:
    by_tender: dict[int, list[TenderScore]] = {}
    for row in newest_scores(tender_ids):
        by_tender.setdefault(row.tender_id, []).append(row)
    return {tender_id: _score(rows) for tender_id, rows in by_tender.items()}


def points(score: Decimal, pass_mark: Decimal | None = None) -> int:
    return int(shown(score, pass_mark).partition("/")[0])


def _score(rows: list[TenderScore]) -> Score:
    lots = tuple(_lot(row) for row in rows if row.lot != ALL_LOTS)
    scored = [
        (row.mandatory_status == Mandatory.PASS, row.technical_estimate, row)
        for row in rows
        if row.technical_estimate is not None
    ]
    if not scored:
        return Score(lots=lots)
    # As "Best chances" ranks: a lot that passes the mandatory gate comes before any that fails.
    passes, estimate, best = max(scored, key=lambda one: one[:2])
    focus = settings.TENDERSCOUT_CONFIG.settings.estimated_score.focus_min_score
    star = "⭐ " if passes and focus is not None and estimate >= focus else ""
    lot = "" if best.lot == ALL_LOTS else f" (lot {one_line(best.lot)})"
    gate = "" if passes else f", mandatory {_gate(best)}"
    text = f"{star}{shown(estimate, best.pass_mark)}{lot}{gate}"
    return Score(text, points(estimate, best.pass_mark), lots)


def _lot(row: TenderScore) -> str:
    estimate = row.technical_estimate
    score = NO_SCORE if estimate is None else shown(estimate, row.pass_mark)
    return f"Lot {one_line(row.lot)}: {score}, mandatory {_gate(row)}"


def _gate(row: TenderScore) -> str:
    return (row.mandatory_status or Mandatory.NOT_CONFIRMED).replace("_", " ")
