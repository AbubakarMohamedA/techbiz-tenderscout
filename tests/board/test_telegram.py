"""The board in the owner's main chat, pinned, and `/deadlines` (§14.3, §14.7)."""

from __future__ import annotations

from datetime import timedelta

import pytest

from common.storage import ObjectStore
from tenderscout.board import send_board
from tenderscout.notify.delivery import Sent
from tenderscout.telegram.api import MAX_TEXT, TelegramError
from tenderscout.telegram.commands import LATER, commands
from tenderscout.telegram.messages import say
from tests.board.conftest import Clock
from tests.board.nights import TELEGRAM, at, boards, both_read, finished, scored
from tests.telegram.fake_api import OWNER, FakeApi

pytestmark = [
    pytest.mark.fr("FR-044"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("both_on", "clock"),
]


def _next_night(clock: Clock) -> None:
    clock("2026-12-18 02:00")
    both_read("2026-12-18 00:00")


def test_it_is_posted_with_its_files_and_pinned(
    store: ObjectStore, api: FakeApi
) -> None:
    both_read()
    scored(finished("ORPP/2", "2026-12-21 11:00"), 84)
    assert send_board(store, api)
    [(chat, text)] = api.sent
    assert chat == OWNER
    assert text.startswith("Deadline Board — Thu 17 Dec 2026 — 1 open tender")
    assert "ORPP/2" in text
    assert "84/100" in text
    assert [name for name, _ in api.files] == [
        "Deadline_Board_2026-12-17.xlsx",
        "TenderScout_Deadlines.ics",
    ]
    assert api.pinned == [101]
    assert api.unpinned == []


def test_it_replaces_the_pin_of_the_night_before(
    store: ObjectStore, api: FakeApi, clock: Clock
) -> None:
    both_read()
    assert send_board(store, api)
    _next_night(clock)
    assert send_board(store, api)
    assert api.pinned == [101, 102]
    assert api.unpinned == [101]


def test_an_old_board_the_owner_deleted_does_no_harm(
    store: ObjectStore, api: FakeApi, clock: Clock
) -> None:
    both_read()
    assert send_board(store, api)
    _next_night(clock)
    api.refuse = lambda method, what: TelegramError(400) if method == "unpin" else None
    result = send_board(store, api)
    assert result is not None
    assert result["telegram"] is Sent.SENT


def test_a_pin_that_fails_is_tried_again_without_posting_twice(
    store: ObjectStore, api: FakeApi
) -> None:
    """Pinning twice does no harm, so no answer at all is tried again too."""
    both_read()
    api.refuse = lambda method, what: (
        TelegramError(0, unsure=True) if method == "pin" else None
    )
    first = send_board(store, api)
    assert first == {"email": Sent.SENT, "telegram": Sent.AGAIN}
    api.refuse = lambda method, what: None
    assert send_board(store, api) == {"telegram": Sent.SENT}
    assert (len(api.sent), len(api.files)) == (1, 2)
    assert api.pinned == [101]
    assert [row.status for row in boards(TELEGRAM)] == ["SENT"]


def test_a_post_that_may_have_arrived_is_not_sent_again(
    store: ObjectStore, api: FakeApi
) -> None:
    both_read()
    api.refuse = lambda method, what: TelegramError(0, unsure=True)
    result = send_board(store, api)
    assert result == {"email": Sent.SENT, "telegram": Sent.FAILED}
    api.refuse = lambda method, what: None
    assert send_board(store, api) is None
    assert api.sent == []


def test_a_long_board_fits_in_one_message_with_the_first_to_close(
    store: ObjectStore, api: FakeApi
) -> None:
    both_read()
    first = at("2027-01-14 10:00")
    for number in range(60):
        closes = f"{first + timedelta(hours=number):%Y-%m-%d %H:%M}"
        finished(f"REF/{number:02d}", closes, title="Records system " * 8)
    assert send_board(store, api)
    [(_, text)] = api.sent
    assert len(text.encode("utf-16-le")) // 2 <= MAX_TEXT
    assert "REF/00" in text
    assert "REF/59" not in text
    shown = text.count("REF/")
    assert f"{60 - shown} more: /deadlines" in text


def test_deadlines_shows_the_present_board_at_any_time() -> None:
    assert "deadlines" not in LATER
    for number in range(60):
        finished(f"REF/{number:02d}", "2027-01-14 10:00")
    [message] = commands(str, say)["deadlines"].run("")
    assert message.text.startswith("Deadline Board")
    assert message.text.count("REF/") >= 60
