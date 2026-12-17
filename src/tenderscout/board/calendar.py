"""`TenderScout_Deadlines.ics` (§14.7): one event per closing date and per clarification deadline. The
other dated events come with the event reminders (§14.8, FR-057)."""

from __future__ import annotations

import datetime as dt

from django.utils import timezone
from icalendar import Alarm, Calendar, Event

from tenderscout.board.read import Board
from tenderscout.board.rows import Row, is_whole_day

NAME = "TenderScout_Deadlines.ics"
MIME = "text/calendar"
REMIND = dt.timedelta(days=-3)


def calendar_file(board: Board) -> bytes:
    calendar = Calendar()
    calendar.add("prodid", "-//TechBiz Africa//TenderScout//EN")
    calendar.add("version", "2.0")
    calendar.add("method", "PUBLISH")
    calendar.add("x-wr-calname", "TenderScout deadlines")
    for row in board.open:
        if row.closing:
            calendar.add_component(_event(board, row, "closing", "Closes", row.closing))
        if row.clarification_at:
            calendar.add_component(
                _event(
                    board,
                    row,
                    "clarification",
                    "Clarification deadline",
                    row.clarification_at,
                )
            )
    return bytes(calendar.to_ical())


def _event(board: Board, row: Row, kind: str, label: str, at: dt.datetime) -> Event:
    """Its UID stays the same every night and its sequence rises, so a calendar that has the event
    moves it instead of adding another one."""
    event = Event()
    event.add("uid", f"{kind}-{row.tender_id}@tenderscout")
    event.add("sequence", board.night.toordinal())
    event.add("dtstamp", board.made_at.astimezone(dt.UTC))
    whole_day = is_whole_day(at) and kind != "closing"
    event.add("dtstart", timezone.localdate(at) if whole_day else at.astimezone(dt.UTC))
    event.add("summary", f"{label}: {row.ref} | {row.title}")
    about = [row.entity, f"{row.verdict} · {row.score} · {row.decision}"]
    about += [f"How to submit: {row.submission}", *row.warnings]
    event.add("description", "\n".join(about))
    alarm = Alarm()
    alarm.add("action", "DISPLAY")
    alarm.add("description", f"{label} in 3 days: {row.name}")
    alarm.add("trigger", REMIND)
    event.add_component(alarm)
    return event
