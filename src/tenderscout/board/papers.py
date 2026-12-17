"""Compliance Register items that run out before a tender closes that we pursue, or that nobody has
decided on (§14.7)."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from datetime import date

from django.utils import timezone

from tenderscout.board.rows import Row
from tenderscout.compliance.items import item_of, runs_out
from tenderscout.db.models import ComplianceItem

MOST_NAMED = 8


def papers_that_run_out(rows: Sequence[Row]) -> Iterator[str]:
    """One line per item: many tenders may wait for the same certificate."""
    dated = [
        (timezone.localdate(row.closing), row)
        for row in rows
        if row.closing and row.open_question
    ]
    dated.sort(key=lambda pair: pair[0])
    for item in ComplianceItem.objects.filter(held=True).order_by("key"):
        last_day = runs_out(item)
        if last_day is None:
            continue
        late = [f"{row.name} ({day:%a %d %b})" for day, row in dated if day > last_day]
        if late:
            yield f"{_problem(item, last_day)} Closing after that: {_listed(late)}"


def _problem(item: ComplianceItem, last_day: date) -> str:
    day = f"{last_day:%a %d %b %Y}"
    if item_of(item.key).dated_by_issue:
        return f"{item.key} is too old after {day}: get a fresh copy before submitting."
    return f"{item.key} runs out on {day}: renew it before submitting."


def _listed(names: list[str]) -> str:
    more = len(names) - MOST_NAMED
    text = ", ".join(names[:MOST_NAMED])
    return f"{text} and {more} more" if more > 0 else text
