"""The whole board as it is now (§14.7): which tender goes in which table, and what is said above and
below them. Nothing is sent or stored here."""

from __future__ import annotations

import datetime as dt
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from django.utils import timezone

from tenderscout.board.last import Last, last_board
from tenderscout.board.papers import papers_that_run_out
from tenderscout.board.ready import Progress, is_past_cutoff, unread_portals
from tenderscout.board.rows import Reader, Row, newest_decisions
from tenderscout.board.score import points
from tenderscout.classify.possible import PossibleTender, possible_tenders
from tenderscout.db.choices import VERDICTS
from tenderscout.db.models import Tender, TenderDecision
from tenderscout.eligibility import notice_for
from tenderscout.eligibility.gate import Mandatory
from tenderscout.eligibility.ranking import Chance, best_chances
from tenderscout.eligibility.score_text import shown
from tenderscout.eligibility.verdict import ALL_LOTS
from tenderscout.facts import alert_dates
from tenderscout.facts.display import board_text
from tenderscout.notify.subject import about, one_line
from tenderscout.triage import in_main_queue

_AWAITING = ("OPEN", "CLOSED", "OPENED")  # a submitted bid without an award yet


@dataclass(frozen=True)
class Best:
    """A line of "Best chances"."""

    tender_id: int
    score: str
    points: int
    row: Row


@dataclass(frozen=True)
class Gone:
    tender_id: int
    about: str
    reason: str


@dataclass(frozen=True)
class Board:
    night: dt.date
    made_at: dt.datetime
    tonight: str  # in one line
    unread: tuple[str, ...]  # portals, in red
    calls: tuple[Row, ...]  # supplier registration calls
    rows: tuple[Row, ...]
    chances: tuple[Best, ...]
    submitted: tuple[Row, ...]
    gone: tuple[Gone, ...]  # since the last board
    compliance: tuple[str, ...]
    possible: tuple[PossibleTender, ...]
    skipped: tuple[Row, ...]
    nothing_to_build: int  # open too, but only in the weekly digest (§9.3.1)

    @property
    def open(self) -> tuple[Row, ...]:
        """Every row with a deadline ahead, whatever its table."""
        return (*self.calls, *self.rows, *self.skipped)

    @property
    def waits(self) -> bool:
        """Whether a tender of this night is still in its pipeline."""
        return any(row.held for row in self.open)


def read_board() -> Board:
    now = timezone.now()
    night = timezone.localdate(now)
    last = last_board(night)
    tenders = _open_tenders(now) | _submitted_tenders()
    decisions = newest_decisions(tenders)
    tables: dict[str, list[int]] = {}
    for pk, tender in tenders.items():
        tables.setdefault(_table(tender, decisions.get(pk)), []).append(pk)
    reader = Reader(tenders, decisions, last)
    rows = reader.rows(tables.get("rows", ()), numbered=True)
    calls, skipped, submitted = (
        tuple(reader.rows(tables.get(name, ())))
        for name in ("calls", "skipped", "submitted")
    )
    shown_now = {row.tender_id for row in (*rows, *calls, *skipped, *submitted)}
    gone = _gone(last, shown_now, now)
    return Board(
        night=night,
        made_at=now,
        tonight=_tonight([*calls, *rows, *skipped], len(rows), gone),
        unread=tuple(unread_portals(night)) if is_past_cutoff(now) else (),
        calls=calls,
        rows=tuple(rows),
        chances=tuple(_chances(rows)),
        submitted=submitted,
        gone=tuple(gone),
        compliance=tuple(papers_that_run_out([*rows, *calls])),
        possible=tuple(possible_tenders()),
        skipped=skipped,
        nothing_to_build=len(tables.get("digest", ())),
    )


def _open_tenders(now: dt.datetime) -> dict[int, Tender]:
    found = Tender.objects.filter(is_software=True, status="OPEN").select_related("pe")
    tenders = found.in_bulk()
    closing = alert_dates(tenders)
    return {pk: t for pk, t in tenders.items() if closing.get(pk, now) >= now}


def _submitted_tenders() -> dict[int, Tender]:
    asked = TenderDecision.objects.filter(decision="SUBMITTED").values("tender_id")
    found = Tender.objects.filter(pk__in=asked, status__in=_AWAITING)
    tenders = found.select_related("pe").in_bulk()
    last = newest_decisions(tenders)
    return {pk: t for pk, t in tenders.items() if last[pk].decision == "SUBMITTED"}


def _table(tender: Tender, decision: TenderDecision | None) -> str:
    """A tender is in one table. With nothing to build it is on the board only when a person wants
    it there."""
    decided = decision.decision if decision else None
    if decided == "SUBMITTED":
        return "submitted"
    if decided == "SKIP":
        return "skipped"
    if tender.is_registration_call:
        return "calls"
    by_person = decision is not None and decision.decided_by != "AUTO"
    return "rows" if by_person or in_main_queue(tender) else "digest"


def _chances(rows: Iterable[Row]) -> Iterable[Best]:
    """The same tenders as the main table, the best score first (§11.9.2)."""
    by_id = {row.tender_id: row for row in rows}
    for one in best_chances():
        if row := by_id.get(one.tender_id):
            yield Best(one.tender_id, _chance_text(one), points(one.score), row)


def _chance_text(one: Chance) -> str:
    star = "⭐ " if one.star else ""
    lot = "" if one.lot == ALL_LOTS else f" (lot {one_line(one.lot)})"
    gaps = "" if one.mandatory == Mandatory.PASS else " · gaps to close first"
    below = " · below its pass mark" if one.passes is False else ""
    return f"{star}{shown(one.score)}{lot}{gaps}{below}"


def _gone(last: Last, shown_now: set[int], now: dt.datetime) -> list[Gone]:
    left = [pk for pk in last.closings if pk not in shown_now]
    tenders = Tender.objects.in_bulk(left)
    closing = alert_dates(tenders)
    return [
        Gone(pk, about(tenders[pk]), _why(tenders[pk], closing, now))
        for pk in left
        if pk in tenders
    ]


def _why(tender: Tender, closing: Mapping[int, dt.datetime], now: dt.datetime) -> str:
    at = closing.get(tender.pk)
    if tender.status == "CANCELLED":
        return "Cancelled"
    if at and at <= now:
        return f"Closed on {board_text(at)}"
    if tender.status != "OPEN":
        return "Closed"
    if not tender.is_software:
        return "Not a software tender after all"
    return "Nothing to build: in the weekly digest"


def _tonight(everything: list[Row], open_rows: int, gone: list[Gone]) -> str:
    new = [row for row in everything if "NEW" in row.marks]
    updated = [row for row in everything if "UPDATED" in row.marks]
    cancelled = sum(one.reason == "Cancelled" for one in gone)
    states = Counter(row.progress for row in everything)
    rest = [
        f"{count} {text}"
        for count, text in (
            (states[Progress.PROCESSING], "still processing"),
            (states[Progress.FAILED], "could not be delivered"),
        )
        if count
    ]
    below = f"{open_tenders(open_rows)} below" if open_rows else "no tender is open"
    if not (new or updated or cancelled):
        more = f" {', '.join(rest)}." if rest else ""
        return f"No new tenders tonight; {below}.{more}"
    counts = Counter(row.verdict_code for row in (*new, *updated))
    verdicts = [f"{notice_for(v).label}: {counts[v]}" for v in VERDICTS if counts[v]]
    parts = [f"New: {len(new)}", f"updated: {len(updated)}", f"cancelled: {cancelled}"]
    parts += [", ".join(verdicts)] if verdicts else []
    return f"{' · '.join([*parts, *rest, below])}."


def open_tenders(count: int) -> str:
    if count == 0:
        return "no open tenders"
    return "1 open tender" if count == 1 else f"{count} open tenders"
