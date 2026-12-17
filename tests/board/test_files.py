"""`TenderScout_Deadlines.ics` and `Deadline_Board_<date>.xlsx` (§14.7)."""

from __future__ import annotations

import io
from datetime import date, datetime, timedelta
from typing import Any

import icalendar
import pytest
from openpyxl import load_workbook

from tenderscout.board import read_board
from tenderscout.board.calendar import calendar_file
from tenderscout.board.workbook import board_workbook
from tests.board.conftest import Clock
from tests.board.nights import at, decided, finished, scored

pytestmark = [
    pytest.mark.fr("FR-044"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("both_on", "clock"),
]


def events(data: bytes) -> dict[str, Any]:
    calendar: Any = icalendar.Calendar.from_ical(data)
    found = {str(e["UID"]).split("@")[0]: e for e in calendar.walk("VEVENT")}
    assert len(found) == len(calendar.walk("VEVENT"))
    return found


# --- the listed test ----------------------------------------------------------------------------
def test_one_event_per_closing_and_per_clarification_deadline() -> None:
    both = finished(
        "BOTH", "2027-01-14 10:00", clarification_deadline=at("2027-01-07 17:00")
    )
    one = finished("ONE", "2027-01-15 11:00")
    finished("NONE", None)
    call = finished("CALL", "2027-01-20 11:00", is_registration_call=True)
    decided(one, "PURSUE")
    found = events(calendar_file(read_board()))
    assert set(found) == {
        f"closing-{both.pk}",
        f"clarification-{both.pk}",
        f"closing-{one.pk}",
        f"closing-{call.pk}",
    }
    closing = found[f"closing-{both.pk}"]
    assert closing["DTSTART"].dt == at("2027-01-14 10:00")
    assert closing["SUMMARY"] == "Closes: BOTH | System of BOTH"
    question = found[f"clarification-{both.pk}"]
    assert question["DTSTART"].dt == at("2027-01-07 17:00")
    assert question["SUMMARY"].startswith("Clarification deadline: BOTH")
    for event in found.values():
        [alarm] = event.walk("VALARM")
        assert alarm["TRIGGER"].dt == timedelta(days=-3)


# --- more ---------------------------------------------------------------------------------------
def test_the_calendar_keeps_its_ids_and_moves_the_event(clock: Clock) -> None:
    tender = finished("A", "2027-01-14 10:00")
    [before] = events(calendar_file(read_board())).values()
    clock("2026-12-18 02:00")
    tender.closing_at = at("2027-01-21 10:00")
    tender.save()
    [after] = events(calendar_file(read_board())).values()
    assert before["UID"] == after["UID"]
    assert after["SEQUENCE"] > before["SEQUENCE"]
    assert after["DTSTART"].dt == at("2027-01-21 10:00")


def test_a_day_without_a_time_is_a_whole_day_in_the_calendar() -> None:
    tender = finished(
        "A", "2027-01-14 10:00", clarification_deadline=at("2027-01-07 00:00")
    )
    event = events(calendar_file(read_board()))[f"clarification-{tender.pk}"]
    assert event["DTSTART"].dt == date(2027, 1, 7)


def test_a_title_cannot_add_lines_to_the_calendar() -> None:
    finished("A", "2027-01-14 10:00", title="X\r\nEND:VEVENT\r\nBEGIN:VEVENT, y; z")
    [event] = events(calendar_file(read_board())).values()
    assert event["SUMMARY"] == "Closes: A | X END:VEVENT BEGIN:VEVENT, y; z"


def test_an_empty_board_makes_both_files() -> None:
    board = read_board()
    assert events(calendar_file(board)) == {}
    assert load_workbook(io.BytesIO(board_workbook(board))).sheetnames


def _table(sheet: Any) -> list[dict[str, Any]]:
    head, *rows = [[cell.value for cell in row] for row in sheet.iter_rows()]
    return [dict(zip(head, row, strict=True)) for row in rows]


def test_the_workbook_has_the_same_rows_and_can_be_sorted() -> None:
    second = finished("B", "2027-01-15 10:00", title="=HYPERLINK(1)")
    first = finished("A", "2027-01-14 10:30", entity="Registrar")
    scored(first, 84.4)
    scored(second, 60)
    finished("NONE", None)
    decided(finished("SKIP", "2027-01-01 10:00"), "SKIP")
    book = load_workbook(io.BytesIO(board_workbook(read_board())))
    sheet = book["Deadline Board"]
    rows = _table(sheet)
    assert [row["Ref"] for row in rows] == ["A", "B", "NONE", "SKIP"]
    assert rows[0]["Closes (EAT)"] == datetime(2027, 1, 14, 10, 30)  # a real date
    assert rows[0]["Score"] == 84  # a number
    assert rows[0]["Procuring entity"] == "Registrar"
    assert rows[1]["Title"] == "=HYPERLINK(1)"
    assert sheet["F3"].data_type == "s"  # words, not a formula
    assert rows[2]["Closes (EAT)"] is None
    assert rows[3]["Decision"] == "Skip"
    assert sheet.auto_filter.ref.startswith("A1:")
    best = _table(book["Best chances"])
    assert [row["Ref"] for row in best] == ["A", "B"]
