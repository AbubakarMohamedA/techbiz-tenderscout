"""The rest of the board: best chances, what left it, compliance and possible tenders (§14.7)."""

from __future__ import annotations

from datetime import date

import pytest

from common.storage import ObjectStore
from tenderscout.board import read_board, send_board
from tenderscout.board.text import whole_text
from tests.board.conftest import Clock
from tests.board.nights import (
    at,
    both_read,
    decided,
    finished,
    found,
    judged,
    scored,
)
from tests.eligibility.asking import answer
from tests.telegram.fake_api import FakeApi

pytestmark = [
    pytest.mark.fr("FR-044"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("both_on", "clock"),
]


def test_best_chances_are_the_same_tenders_by_score() -> None:
    low, high, fails, skipped, licence = (
        finished(ref, "2027-01-14 10:00") for ref in ("LOW", "HIGH", "F", "S", "L")
    )
    scored(low, 60)
    scored(high, 92)
    scored(fails, 99, "FAIL")
    scored(skipped, 95)
    decided(skipped, "SKIP")
    scored(licence, 96)
    licence.nothing_to_build = True
    licence.save()
    assert [c.tender_id for c in read_board().chances] == [high.pk, low.pk]


def _second_night(store: ObjectStore, api: FakeApi, clock: Clock) -> None:
    both_read()
    assert send_board(store, api)
    clock("2026-12-18 02:00")
    both_read("2026-12-18 00:00")


def test_what_left_the_board_since_the_last_one_with_the_reason(
    store: ObjectStore, api: FakeApi, clock: Clock
) -> None:
    finished("STAYS", "2027-01-14 10:00")
    closed = finished("CLOSED", "2026-12-17 10:00")
    cancelled = finished("CANCELLED", "2027-01-14 10:00")
    other = finished("OTHER", "2027-01-14 10:00")
    licence = finished("LICENCE", "2027-01-14 10:00")
    finished("LONG AGO", "2026-12-01 10:00")
    _second_night(store, api, clock)
    cancelled.status, other.is_software = "CANCELLED", False
    licence.nothing_to_build = True
    for tender in (cancelled, other, licence):
        tender.save()
    board = read_board()
    assert {gone.tender_id: gone.reason for gone in board.gone} == {
        closed.pk: "Closed on Thu 17 Dec 2026 10:00",
        cancelled.pk: "Cancelled",
        other.pk: "Not a software tender after all",
        licence.pk: "Nothing to build: in the weekly digest",
    }
    assert board.tonight.startswith("New: 0 · updated: 0 · cancelled: 1")


def test_a_closing_date_that_moved_shows_old_and_new(
    store: ObjectStore, api: FakeApi, clock: Clock
) -> None:
    moved = finished("MOVED", "2026-12-23 10:00")
    finished("FIRST", "2026-12-28 10:00")
    _second_night(store, api, clock)
    moved.closing_at = at("2027-01-05 10:00")
    moved.save()
    first, second = read_board().rows
    assert (first.ref, first.was) == ("FIRST", None)
    assert (second.ref, second.was) == ("MOVED", "Wed 23 Dec 2026 10:00")
    assert "UPDATED" in second.marks


def test_a_tender_found_in_the_day_is_new_on_the_next_board(
    store: ObjectStore, api: FakeApi, clock: Clock
) -> None:
    """PPIP is read every hour (ADR 0051)."""
    _second_night(store, api, clock)
    finished("DAY", "2027-01-14 10:00", first_seen_at=at("2026-12-17 14:00"))
    assert read_board().rows[0].marks == ("NEW",)


def test_compliance_items_that_run_out_before_a_tender_closes() -> None:
    answer("TAX_COMPLIANCE", valid_until=date(2026, 12, 20))
    answer("SINGLE_BUSINESS_PERMIT", valid_until=date(2027, 12, 31))
    answer("ISO_27001", False, valid_until=date(2026, 12, 1))
    finished("BEFORE", "2026-12-20 10:00")  # the last day still counts
    decided(finished("BID", "2026-12-22 10:00"), "PURSUE")
    finished("OPEN", "2026-12-23 10:00")
    decided(finished("AUTO", "2026-12-24 10:00"), "WATCH", by="AUTO")
    decided(finished("WATCHED", "2026-12-24 10:00"), "WATCH")
    decided(finished("SKIPPED", "2026-12-24 10:00"), "SKIP")
    [warning] = read_board().compliance
    assert warning == (
        "TAX_COMPLIANCE runs out on Sun 20 Dec 2026: renew it before submitting."
        " Closing after that: BID (Tue 22 Dec), OPEN (Wed 23 Dec), AUTO (Thu 24 Dec)"
    )


def test_an_item_dated_by_its_issue_gets_too_old() -> None:
    answer("CR12", issued_on=date(2026, 6, 30))  # good for six months
    answer("TAX_COMPLIANCE")  # no date recorded
    finished("LATE", "2026-12-31 10:00")
    assert read_board().compliance == (
        "CR12 is too old after Wed 30 Dec 2026: get a fresh copy before submitting."
        " Closing after that: LATE (Thu 31 Dec)",
    )


def test_tenders_with_nothing_to_build_are_counted_below_the_board() -> None:
    finished("ONE", "2027-01-14 10:00", nothing_to_build=True)
    assert "1 open tender has nothing to build" in whole_text(read_board())
    finished("TWO", "2027-01-14 10:00", nothing_to_build=True)
    assert "2 open tenders have nothing to build" in whole_text(read_board())


def test_possible_software_tenders_are_listed_to_check() -> None:
    maybe = found(
        "MAYBE", "2027-01-14 10:00", is_software=None, software_confidence=0.5
    )
    board = read_board()
    assert board.rows == ()
    assert [p.tender_id for p in board.possible] == [maybe.pk]


def test_verdicts_of_tonight_are_counted() -> None:
    for number, verdict in enumerate(["ELIGIBLE", "NEEDS_REVIEW", "NEEDS_REVIEW"]):
        tender = found(
            f"N{number}", "2027-01-14 10:00", first_seen_at=at("2026-12-17 00:10")
        )
        judged(tender, verdict)
    assert read_board().tonight == (
        "New: 3 · updated: 0 · cancelled: 0 · ELIGIBLE: 1, NEEDS REVIEW: 2"
        " · 3 still processing · 3 open tenders below."
    )
