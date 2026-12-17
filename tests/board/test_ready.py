"""When the board goes out: after the night's last tender, or at the cut-off (§14.7, §8.5)."""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from common.storage import ObjectStore
from tenderscout.board import read_board, send_board
from tenderscout.notify import could_not_prepare
from tenderscout.notify.delivery import Sent
from tests.board.conftest import Clock
from tests.board.nights import (
    boards,
    both_read,
    evaluated,
    finished,
    found,
    judged,
    ran,
    told,
)
from tests.notify.conftest import Configure
from tests.notify.tenders import html, sent
from tests.telegram.fake_api import FakeApi

pytestmark = [
    pytest.mark.fr("FR-044"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("both_on", "clock"),
]


# --- the listed tests ---------------------------------------------------------------------------
def test_sent_only_after_the_last_tender_of_the_run_is_told(
    store: ObjectStore, api: FakeApi
) -> None:
    finished("A/1", "2027-01-14 10:00")
    last = found("A/2", "2027-01-15 10:00")
    evaluated(last)
    assert send_board(store, api) is None  # no portal has been read yet
    ran("PPIP")
    assert send_board(store, api) is None  # e-GP is still to come
    ran("EGP")
    assert send_board(store, api) is None  # A/2 is in its pipeline
    judged(last)
    assert send_board(store, api) is None  # its own e-mail has not gone yet
    assert sent() == []
    assert api.sent == []
    told(last)
    assert send_board(store, api) == {"email": Sent.SENT, "telegram": Sent.SENT}
    assert "still processing" not in html(sent()[0]).lower()


def test_at_the_cut_off_it_goes_with_still_processing_rows(
    store: ObjectStore, api: FakeApi, clock: Clock
) -> None:
    both_read()
    done = finished("A/1", "2027-01-14 10:00")
    late = found("A/2", "2027-01-15 10:00")
    evaluated(late)
    clock("2026-12-17 06:29")
    assert send_board(store, api) is None
    clock("2026-12-17 06:30")
    assert send_board(store, api) is not None
    rows = {row.tender_id: row for row in read_board().rows}
    assert "STILL PROCESSING" in rows[late.pk].marks
    assert "STILL PROCESSING" not in rows[done.pk].marks
    [message] = sent()
    assert html(message).count("STILL PROCESSING") == 1
    assert "1 still processing" in html(message)


def test_sent_every_night_even_with_no_new_tenders(
    store: ObjectStore, api: FakeApi, clock: Clock
) -> None:
    both_read()
    finished("A/1", "2027-01-14 10:00")
    finished("A/2", "2027-01-15 10:00")
    assert send_board(store, api)
    clock("2026-12-18 02:00")
    both_read("2026-12-18 00:00")
    assert send_board(store, api)
    assert [row.payload["night"] for row in boards()] == ["2026-12-17", "2026-12-18"]
    assert "No new tenders tonight; 2 open tenders below." in html(sent()[1])


def test_a_night_without_any_open_tender_has_a_board_too(
    store: ObjectStore, api: FakeApi
) -> None:
    both_read()
    assert send_board(store, api)
    assert "no open tenders" in sent()[0].subject
    assert "No new tenders tonight; no tender is open." in html(sent()[0])
    assert len(api.files) == 2


# --- more of §14.7 and §8.5 ---------------------------------------------------------------------
def test_one_board_a_night(store: ObjectStore, api: FakeApi, clock: Clock) -> None:
    both_read()
    assert send_board(store, api)
    assert send_board(store, api) is None
    clock("2026-12-17 23:59")
    assert send_board(store, api) is None
    assert (len(sent()), len(api.sent)) == (1, 1)


def test_a_portal_that_could_not_be_read_is_waited_for_then_named(
    store: ObjectStore, api: FakeApi, clock: Clock
) -> None:
    ran("PPIP")
    ran("EGP", "HALTED")
    assert send_board(store, api) is None  # the catch-up runs may still read it
    clock("2026-12-17 06:30")
    assert send_board(store, api)
    words = "e-GP could not be read tonight: check the portal yourself."
    assert words in html(sent()[0])
    assert words in api.texts[0]
    assert "PPIP could not be read" not in html(sent()[0])


def test_a_catch_up_that_worked_is_enough(store: ObjectStore, api: FakeApi) -> None:
    ran("PPIP")
    ran("EGP", "FAILED")
    ran("EGP", "SUCCEEDED", "2026-12-17 01:00")
    assert send_board(store, api)


def test_it_waits_while_a_portal_is_being_read(
    store: ObjectStore, api: FakeApi, clock: Clock
) -> None:
    both_read()
    ran("PPIP", "RUNNING", "2026-12-17 01:59")
    assert send_board(store, api) is None
    clock("2026-12-17 06:30")
    assert send_board(store, api)
    assert "could not be read" not in html(sent()[0])


def test_only_the_portals_that_are_on_count(
    settings: Any, store: ObjectStore, api: FakeApi
) -> None:
    env = settings.TENDERSCOUT_ENV
    crawl = dataclasses.replace(env.crawl, egp_enabled=False)
    settings.TENDERSCOUT_ENV = dataclasses.replace(env, crawl=crawl)
    ran("PPIP")
    assert send_board(store, api)


def test_a_tender_whose_messages_failed_for_good_holds_nothing_up(
    store: ObjectStore, api: FakeApi
) -> None:
    both_read()
    tender = found("A/1", "2027-01-14 10:00")
    evaluated(tender)
    judged(tender)
    told(tender, status="FAILED")
    assert send_board(store, api)
    assert "1 could not be delivered" in html(sent()[0])


def test_a_tender_whose_message_could_not_be_made_holds_nothing_up(
    store: ObjectStore, api: FakeApi, clock: Clock
) -> None:
    both_read()
    tender = found("A/1", "2027-01-14 10:00")
    evaluated(tender)
    for channel in ("email", "telegram"):
        could_not_prepare(tender.pk, ValueError("x"), channel)
    assert send_board(store, api)
    clock("2026-12-18 02:00")
    both_read("2026-12-18 00:00")
    evaluated(tender, version=2, when="2026-12-18 00:10")  # a new version, a new try
    assert send_board(store, api) is None


def test_an_old_tender_that_is_stuck_is_marked_and_does_not_hold_up_the_night(
    store: ObjectStore, api: FakeApi
) -> None:
    both_read()
    evaluated(found("A/1", "2027-01-14 10:00"), when="2026-12-14 01:00")
    assert send_board(store, api)
    assert "STILL PROCESSING" in html(sent()[0])


def test_nothing_is_sent_while_both_channels_are_off(
    store: ObjectStore, api: FakeApi, mail_on: Configure
) -> None:
    both_read()
    mail_on(channels=())
    assert send_board(store, api) is None
    assert boards() == []
