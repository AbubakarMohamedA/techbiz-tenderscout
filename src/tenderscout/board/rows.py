"""One row of the board per tender (§14.7), with everything in words."""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from django.conf import settings
from django.utils import timezone

from tenderscout.board.days_off import day_off_warning
from tenderscout.board.facts import is_on_paper, registration, security, submission
from tenderscout.board.last import Last, changed_since
from tenderscout.board.ready import Progress, progress
from tenderscout.board.score import Score, read_scores
from tenderscout.db.models import (
    EligibilityAssessment,
    ProcessingLedger,
    Tender,
    TenderDecision,
)
from tenderscout.eligibility import notice_for
from tenderscout.facts import alert_dates, deadlines
from tenderscout.facts.deadlines import DATE_MISSING, Deadline
from tenderscout.facts.display import board_text
from tenderscout.notify.content import by_hand_text
from tenderscout.notify.subject import NO_REFERENCE, one_line, short
from tenderscout.packs.notice import notices
from tenderscout.packs.summary import Link, portal_link
from tenderscout.telegram.card import NOT_ASSESSED, decision_words, time_left

TONES = ("red", "amber", "blue")  # of the bands of settings.yaml; later ones are grey
_EVENTS = {"pre_bid_meeting_at": "pre-bid meeting", "site_visit_at": "site visit"}
_MANDATORY = {
    "pre_bid_meeting_at": "pre_bid_mandatory",
    "site_visit_at": "site_visit_mandatory",
}


@dataclass(frozen=True)
class Row:
    tender_id: int
    number: int | None  # its place in the main table
    closing: dt.datetime | None
    closes: str
    was: str | None  # the closing date of the last board, when that was another one
    conflict: bool  # the sources disagree: `closing` is the earliest
    left: str
    band: str
    tone: str
    ref: str
    title: str
    entity: str
    verdict_code: str | None
    verdict: str
    score: str
    points: int | None
    lots: tuple[str, ...]
    decision: str
    pursued: bool
    open_question: bool  # PURSUE, or no person has decided: our papers must hold
    clarification_at: dt.datetime | None
    clarification: str
    security: str
    method: str
    registration: str  # ours with the entity, for invitations and registration calls
    submission: str
    event: str  # the next one that is mandatory
    marks: tuple[str, ...]
    by_hand: str | None
    warnings: tuple[str, ...]
    links: tuple[Link, ...]
    progress: Progress
    held: bool  # the board waits for it

    @property
    def name(self) -> str:
        return self.ref if self.ref != NO_REFERENCE else self.title


def is_whole_day(at: dt.datetime) -> bool:
    """A day given without a time is stored as its midnight (ADR 0016)."""
    return timezone.localtime(at).time() == dt.time()


def newest_decisions(tender_ids: Iterable[int]) -> dict[int, TenderDecision]:
    rows = TenderDecision.objects.filter(tender_id__in=list(tender_ids))
    return {
        row.tender_id: row
        for row in rows.order_by("decided_at", "id")
        if row.tender_id and row.decision
    }


class Reader:
    """Reads what the rows share once, then makes them one by one, in the order of the dates."""

    def __init__(
        self,
        tenders: Mapping[int, Tender],
        decisions: Mapping[int, TenderDecision],
        last: Last,
    ) -> None:
        self._tenders, self._decisions, self._last = tenders, decisions, last
        self._now = timezone.now()
        self._today = timezone.localdate(self._now)
        self._deadlines = {one.tender_id: one for one in deadlines(tenders)}
        self._verdicts = dict(
            EligibilityAssessment.objects.filter(tender_id__in=list(tenders))
            .order_by("id")
            .values_list("tender_id", "verdict")
        )
        self._evaluated = dict(
            ProcessingLedger.objects.filter(tender_id__in=list(tenders)).values_list(
                "tender_id", "last_evaluated_at"
            )
        )
        self._scores = read_scores(tenders)
        self._changed = changed_since(last.since)
        keys = ("clarification_deadline", *_EVENTS)
        self._dates = {key: alert_dates(tenders, key) for key in keys}

    def rows(self, tender_ids: Iterable[int], *, numbered: bool = False) -> list[Row]:
        wanted = set(tender_ids)
        ordered = [pk for pk in self._deadlines if pk in wanted]
        return [
            self._row(self._tenders[pk], number if numbered else None)
            for number, pk in enumerate(ordered, start=1)
        ]

    def _row(self, tender: Tender, number: int | None) -> Row:
        deadline = self._deadlines[tender.pk]
        verdict = self._verdicts.get(tender.pk)
        score = self._scores.get(tender.pk, Score())
        decision = self._decisions.get(tender.pk)
        band, tone = self._band(deadline.at)
        method = settings.TENDERSCOUT_CONFIG.methods.methods.get(tender.method_code)
        state = progress(tender.pk, verdict)
        by_hand = by_hand_text(tender.pk)
        is_new = tender.first_seen_at >= self._last.since
        was = None if is_new else self._was(deadline)
        is_updated = not is_new and (was is not None or tender.pk in self._changed)
        marks = {
            "NEW": is_new,
            "UPDATED": is_updated,
            "ACT NOW": bool(method and method.act_now),
            "ADDED BY HAND": by_hand is not None,
            "STILL PROCESSING": state is Progress.PROCESSING,
        }
        asked_by = self._date(tender, "clarification_deadline")
        return Row(
            tender_id=tender.pk,
            number=number,
            closing=deadline.at,
            closes=deadline.text,
            was=was,
            conflict=deadline.conflict,
            left=time_left(deadline.at) if deadline.at else "",
            band=band,
            tone=tone,
            ref=one_line(tender.tender_ref or "") or NO_REFERENCE,
            title=short(tender.title),
            entity=one_line(tender.pe.name) if tender.pe else "entity not given",
            verdict_code=verdict,
            verdict=notice_for(verdict).label if verdict else NOT_ASSESSED,
            score=score.text,
            points=score.points,
            lots=score.lots,
            decision=decision_words(decision),
            pursued=decision is not None and decision.decision == "PURSUE",
            open_question=decision is None
            or decision.decision == "PURSUE"
            or decision.decided_by == "AUTO",
            clarification_at=asked_by,
            clarification=self._clarification(asked_by),
            security=security(tender),
            method=method.label if method else "not known",
            registration=registration(tender),
            submission=submission(tender),
            event=self._event(tender),
            marks=tuple(name for name, is_so in marks.items() if is_so),
            by_hand=by_hand,
            warnings=tuple(self._warnings(tender, deadline.at, asked_by)),
            links=tuple(portal_link(tender, notice) for notice in notices(tender)),
            progress=state,
            held=state is Progress.PROCESSING and self._is_of_tonight(tender),
        )

    def _date(self, tender: Tender, key: str) -> dt.datetime | None:
        """The earliest that the sources give, or what the portal showed."""
        found: dt.datetime | None = self._dates[key].get(tender.pk)
        return found or getattr(tender, key)

    def _is_of_tonight(self, tender: Tender) -> bool:
        evaluated = self._evaluated.get(tender.pk)
        started = max(filter(None, (tender.first_seen_at, evaluated)))
        return bool(started >= self._last.since)

    def _was(self, deadline: Deadline) -> str | None:
        closings = self._last.closings
        if deadline.tender_id not in closings:
            return None
        before = closings[deadline.tender_id]
        if before == deadline.at:
            return None
        return board_text(before) if before else DATE_MISSING

    def _band(self, at: dt.datetime | None) -> tuple[str, str]:
        if at is None:
            return "No closing date known", "grey"
        days = (timezone.localdate(at) - self._today).days
        first = 0
        bands = settings.TENDERSCOUT_CONFIG.settings.deadline_board.bands_days
        for number, limit in enumerate(bands):
            if days <= limit:
                label = f"in {first} to {limit}" if number else f"within {limit}"
                tone = TONES[number] if number < len(TONES) else "grey"
                return f"Closes {label} days", tone
            first = limit + 1
        return "Closes later", "grey"

    def _passed(self, at: dt.datetime) -> bool:
        if is_whole_day(at):
            return timezone.localdate(at) < self._today
        return at <= self._now

    def _clarification(self, at: dt.datetime | None) -> str:
        if at is None:
            return "not stated"
        day = f"{timezone.localtime(at):%a %d %b %Y}"
        text = day if is_whole_day(at) else board_text(at)
        return f"{text} (passed)" if self._passed(at) else text

    def _event(self, tender: Tender) -> str:
        dates = {
            name: self._date(tender, key)
            for key, name in _EVENTS.items()
            if getattr(tender, _MANDATORY[key])
        }
        ahead = [(at, n) for n, at in dates.items() if at and not self._passed(at)]
        if not ahead:
            return ""
        at, name = min(ahead)
        return f"MANDATORY {name}: {board_text(at)}"

    def _warnings(
        self, tender: Tender, closing: dt.datetime | None, asked_by: dt.datetime | None
    ) -> Iterable[str]:
        on_paper = is_on_paper(tender)
        for name, at in (("Closing", closing), ("Clarification deadline", asked_by)):
            if at is None or self._passed(at):
                continue
            if warning := day_off_warning(timezone.localdate(at)):
                paper = ". Delivered on paper, and offices are closed on those days"
                delivered = on_paper and at == closing
                yield f"⚠ {name}: {warning}{paper if delivered else ''}"
