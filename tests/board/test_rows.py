"""What the board shows about each open tender (§14.7)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from tenderscout.board import read_board
from tenderscout.db.models import PeRegistration, TenderFact, TenderSource
from tenderscout.portals.by_hand import add_intake
from tests.board.nights import at, changed, decided, finished, found, scored

pytestmark = [
    pytest.mark.fr("FR-044"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("both_on", "clock"),
]


# --- the listed tests ---------------------------------------------------------------------------
def test_rows_are_sorted_by_the_current_closing_date() -> None:
    late = finished("LATE", "2027-02-01 10:00")
    finished("SOON", "2026-12-18 10:30")
    finished("NONE", None)
    moved = finished("MOVED", "2027-01-05 10:00")
    assert [r.ref for r in read_board().rows] == ["SOON", "MOVED", "LATE", "NONE"]
    moved.closing_at = at("2027-03-01 10:00")  # an addendum moved it
    moved.save()
    TenderFact.objects.create(  # and the documents of LATE give an earlier date
        tender=late,
        key="closing_at",
        state="STATED",
        source_kind="TDS",
        precedence=3,
        value="2026-12-18T09:00:00+03:00",
    )
    board = read_board()
    assert [r.ref for r in board.rows] == ["LATE", "SOON", "MOVED", "NONE"]
    assert [r.number for r in board.rows] == [1, 2, 3, 4]
    assert board.rows[0].closes == "Fri 18 Dec 2026 09:00"
    assert board.rows[3].closes == "date missing"


def test_a_tender_that_came_by_hand_is_shown_as_added_by_hand() -> None:
    tender = finished("HAND", "2027-01-14 10:00")
    finished("BOT", "2027-01-15 10:00")
    source = TenderSource(tender=tender, portal="EGP", portal_key="41495")
    add_intake(source, "bid-manager", ["a" * 64])
    source.save()
    by_hand, by_bot = read_board().rows
    assert "ADDED BY HAND" in by_hand.marks
    assert "bid-manager" in (by_hand.by_hand or "")
    assert "ADDED BY HAND" not in by_bot.marks
    assert by_bot.by_hand is None


# --- which tenders ------------------------------------------------------------------------------
def test_every_open_software_tender_and_no_other() -> None:
    finished("OPEN", "2027-01-14 10:00")
    finished("PAST", "2026-12-17 01:59")
    finished("GONE", "2027-01-14 10:00", status="CANCELLED")
    finished("OTHER", "2027-01-14 10:00", is_software=False)
    finished("LICENCE", "2027-01-14 10:00", nothing_to_build=True)
    wanted = finished("WANTED", "2027-01-15 10:00", nothing_to_build=True)
    decided(wanted, "PURSUE")  # a person decided: it is on the board all the same
    board = read_board()
    assert [r.ref for r in board.rows] == ["OPEN", "WANTED"]
    assert board.nothing_to_build == 1


def test_skipped_and_submitted_tenders_have_lists_of_their_own() -> None:
    finished("OURS", "2027-01-14 10:00")
    decided(finished("SKIPPED", "2026-12-20 10:00"), "SKIP")
    bid = finished("BID", "2026-12-16 10:00", status="CLOSED")
    decided(bid, "SUBMITTED")
    decided(finished("WON", "2026-12-01 10:00", status="AWARDED"), "SUBMITTED")
    board = read_board()
    assert [r.ref for r in board.rows] == ["OURS"]
    assert [r.ref for r in board.skipped] == ["SKIPPED"]
    assert [r.ref for r in board.submitted] == ["BID"]


def test_registration_calls_are_apart_with_our_status() -> None:
    call = finished(
        "REG",
        "2027-01-14 10:00",
        entity="Agriculture Authority",
        is_registration_call=True,
        method_code="REGISTRATION",
    )
    PeRegistration.objects.create(pe=call.pe, status="APPLIED", category="ICT")
    finished("NORMAL", "2027-01-15 10:00")
    board = read_board()
    assert [r.ref for r in board.calls] == ["REG"]
    assert board.calls[0].registration == "Applied"
    assert [r.ref for r in board.rows] == ["NORMAL"]


# --- one row ------------------------------------------------------------------------------------
def test_a_row_has_everything_to_decide_with() -> None:
    tender = finished(
        "ORPP/2",
        "2026-12-24 11:00",
        verdict="ELIGIBLE_WITH_GAPS",
        entity="Registrar",
        clarification_deadline=at("2026-12-15 17:00"),
        tender_security_amount=Decimal(150000),
        submission_method="PHYSICAL",
        submission_venue="Tender box, 3rd floor",
        pre_bid_meeting_at=at("2026-12-21 09:00"),
        pre_bid_mandatory=True,
        site_visit_at=at("2026-12-18 09:00"),  # not mandatory
    )
    scored(tender, 84)
    decided(tender, "PURSUE")
    TenderSource.objects.create(tender=tender, portal="PPIP", portal_key="x")
    [row] = read_board().rows
    assert (row.title, row.entity) == ("System of ORPP/2", "Registrar")
    assert row.verdict == "ELIGIBLE WITH GAPS"
    assert row.score == "⭐ 84/100"
    assert (row.decision, row.pursued) == ("Pursue", True)
    assert row.left == "7 d 9 h left"
    assert row.band == "Closes in 4 to 7 days"
    assert row.clarification == "Tue 15 Dec 2026 17:00 (passed)"
    assert row.security == "KES 150,000"
    assert row.submission == "Physical: Tender box, 3rd floor"
    assert row.event == "MANDATORY pre-bid meeting: Mon 21 Dec 2026 09:00"
    assert row.method == "OPEN"
    assert row.links[0].url == "https://tenders.go.ke/tenders"


def test_a_row_about_which_little_is_known() -> None:
    found("NEW", "2026-12-18 10:00")
    [row] = read_board().rows
    assert row.verdict == "NOT ASSESSED YET"
    assert (row.score, row.decision) == ("—", "Undecided")
    assert (row.clarification, row.event) == ("not stated", "")
    assert (row.security, row.submission) == ("None stated", "not known yet")
    assert row.entity == "entity not given"


def test_a_clarification_day_without_a_time_is_not_passed_on_that_day() -> None:
    finished("A", "2027-01-14 10:00", clarification_deadline=at("2026-12-17 00:00"))
    assert read_board().rows[0].clarification == "Thu 17 Dec 2026"


def test_the_bands() -> None:
    for ref, day in (("A", "20"), ("B", "21"), ("C", "24"), ("D", "25"), ("E", "31")):
        finished(ref, f"2026-12-{day} 23:00")
    finished("F", "2027-01-01 00:30")
    finished("G", None)
    assert [r.band for r in read_board().rows] == [
        "Closes within 3 days",
        "Closes in 4 to 7 days",
        "Closes in 4 to 7 days",
        "Closes in 8 to 14 days",
        "Closes in 8 to 14 days",
        "Closes later",
        "No closing date known",
    ]


def test_lots_and_a_failed_mandatory_gate_show_in_the_score() -> None:
    lots = finished("LOTS", "2027-01-14 10:00")
    scored(lots, 60, lot="1")
    scored(lots, 90, "FAIL", lot="2")
    [row] = read_board().rows
    assert row.lots == (
        "Lot 1: 60/100, mandatory PASS",
        "Lot 2: 90/100, mandatory FAIL",
    )
    assert row.score == "60/100 (lot 1)"
    scored(finished("FAILS", "2027-01-15 10:00"), 90, "FAIL")
    assert read_board().rows[1].score == "90/100, mandatory FAIL"


def test_invitations_automatic_watch_and_act_now() -> None:
    rfq = finished(
        "RFQ",
        "2027-01-14 10:00",
        entity="Water Agency",
        method_code="RFQ",
        is_invitation_only=True,
    )
    decided(rfq, "WATCH", by="AUTO")
    finished("INTENT", "2027-01-15 10:00", method_code="SINGLE_SOURCE_INTENT")
    quoted, intent = read_board().rows
    assert quoted.method == "🔒 RFQ"
    assert quoted.registration == "not recorded"
    assert quoted.decision == "Watch (auto)"
    assert "ACT NOW" in intent.marks
    assert "ACT NOW" not in quoted.marks
    assert intent.registration == ""


def test_sources_that_disagree_about_the_closing_date_are_marked() -> None:
    tender = finished("A", "2027-01-14 10:00")
    for day in ("2027-01-14", "2027-01-20"):
        TenderFact.objects.create(
            tender=tender,
            key="closing_at",
            state="STATED",
            source_kind="TDS",
            precedence=3,
            value=f"{day}T10:00:00+03:00",
        )
    [row] = read_board().rows
    assert row.conflict
    assert row.closes == "Thu 14 Jan 2027 10:00"


def test_new_and_updated_tenders_are_marked() -> None:
    finished("NEW", "2027-01-14 10:00", first_seen_at=at("2026-12-17 00:10"))
    changed(finished("CHANGED", "2027-01-15 10:00"))
    finished("OLD", "2027-01-16 10:00", first_seen_at=at("2026-12-16 00:10"))
    board = read_board()
    assert [r.marks for r in board.rows] == [("NEW",), ("UPDATED",), ()]
    assert board.tonight == (
        "New: 1 · updated: 1 · cancelled: 0 · ELIGIBLE: 2 · 3 open tenders below."
    )


def test_the_portals_words_stay_on_one_line() -> None:
    finished("A", "2027-01-14 10:00", title="Records\r\nsystem\u202e of the board")
    assert read_board().rows[0].title == "Records system of the board"
