"""The dates the Deadline Board, reminders and alerts use (§7.1, §14.7, §14.8).

`tender.closing_at` is the display copy of the chosen date. When sources disagree an earlier date
may be the right one, so anything that warns about a deadline asks here.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable
from dataclasses import dataclass

from tenderscout.db.models import Tender
from tenderscout.facts.choice import different, earliest, load
from tenderscout.facts.display import board_text
from tenderscout.facts.observation import CLOSING

DATE_MISSING = "date missing"


@dataclass(frozen=True)
class Deadline:
    tender_id: int
    at: dt.datetime | None  # None: no source gives one, so the tender is NEEDS_REVIEW
    conflict: bool  # sources disagree and no person has decided

    @property
    def text(self) -> str:
        return board_text(self.at) if self.at else DATE_MISSING


def alert_dates(
    tender_ids: Iterable[int], key: str = CLOSING
) -> dict[int, dt.datetime]:
    """The earliest date of each tender until a person confirms one. A tender without any is left
    out."""
    ids = list(tender_ids)
    dates: dict[int, dt.datetime] = {}
    if key == CLOSING:  # as the crawler stored it, for tenders whose facts give none
        rows = Tender.objects.filter(pk__in=ids, closing_at__isnull=False)
        dates = dict(rows.values_list("pk", "closing_at"))
    for tender_id, groups in load(ids, key).items():
        if date := earliest(groups, key):
            dates[tender_id] = date
    return dates


def deadlines(tender_ids: Iterable[int]) -> list[Deadline]:
    """One line per tender for the board: earliest first, those without a date last."""
    ids = list(dict.fromkeys(tender_ids))
    dates = alert_dates(ids)
    facts = load(ids, CLOSING)
    lines = [
        Deadline(
            tender_id,
            dates.get(tender_id),
            any(len(different(g)) > 1 for g in facts.get(tender_id, {}).values()),
        )
        for tender_id in ids
    ]
    dated = [line for line in lines if line.at]
    return sorted(dated, key=lambda line: dates[line.tender_id]) + [
        line for line in lines if not line.at
    ]
