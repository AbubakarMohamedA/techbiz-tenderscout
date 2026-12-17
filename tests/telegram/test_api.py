"""The Bot API calls, with a stand-in for the network."""

from __future__ import annotations

import json
import traceback
from typing import Any

import pytest
import urllib3

from tenderscout.telegram.api import (
    MAX_TEXT,
    Button,
    TelegramApi,
    TelegramError,
)

pytestmark = pytest.mark.fr("FR-043")
TOKEN = "123:not-a-real-token"


class Pool:
    def __init__(self, status: int = 200, body: object = None) -> None:
        self.status, self.body = status, body
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def request(self, method: str, url: str, **options: Any) -> urllib3.HTTPResponse:
        self.calls.append((url, options["json"]))
        return urllib3.HTTPResponse(
            body=json.dumps(self.body).encode(), status=self.status
        )


class DeadPool:
    def request(self, method: str, url: str, **options: Any) -> None:
        raise urllib3.exceptions.HTTPError(f"no route to {url}")


def test_updates_asks_from_the_offset() -> None:
    pool = Pool(body={"ok": True, "result": [{"update_id": 7}]})
    assert TelegramApi(TOKEN, pool).updates(5) == [{"update_id": 7}]
    url, body = pool.calls[0]
    assert url == f"https://api.telegram.org/bot{TOKEN}/getUpdates"
    assert body["offset"] == 5


def test_a_long_text_is_cut_to_what_telegram_accepts() -> None:
    pool = Pool(body={"ok": True, "result": {}})
    TelegramApi(TOKEN, pool).send(1, "x" * 5000)
    assert len(pool.calls[0][1]["text"]) == MAX_TEXT


def test_username() -> None:
    pool = Pool(body={"ok": True, "result": {"username": "x_bot"}})
    assert TelegramApi(TOKEN, pool).username() == "x_bot"


def test_leave_and_commands() -> None:
    pool = Pool(body={"ok": True, "result": True})
    api = TelegramApi(TOKEN, pool)
    api.leave(-5)
    api.show_commands({"help": "Help"})
    assert pool.calls[0][1] == {"chat_id": -5}
    assert pool.calls[1][1] == {
        "commands": [{"command": "help", "description": "Help"}]
    }


@pytest.mark.fr("FR-044")
def test_pin_without_a_sound_and_unpin() -> None:
    pool = Pool(body={"ok": True, "result": True})
    api = TelegramApi(TOKEN, pool)
    api.pin(1, 7)
    api.unpin(1, 6)
    (pin, pinned), (unpin, unpinned) = pool.calls
    assert pin.endswith("/pinChatMessage")
    assert pinned == {"chat_id": 1, "message_id": 7, "disable_notification": True}
    assert unpin.endswith("/unpinChatMessage")
    assert unpinned == {"chat_id": 1, "message_id": 6}


@pytest.mark.parametrize(
    ("pool", "status"),
    [
        (Pool(401, {"ok": False}), 401),
        (Pool(200, {"ok": False}), 200),
        (Pool(200, ["odd"]), 200),
        (DeadPool(), 0),
    ],
)
def test_a_failure_never_shows_the_token(pool: Any, status: int) -> None:
    with pytest.raises(TelegramError) as caught:
        TelegramApi(TOKEN, pool).updates(0)
    assert caught.value.status == status
    assert TOKEN not in "".join(traceback.format_exception(caught.value))


class Script:
    """Gives these answers in turn, and keeps what was asked."""

    def __init__(self, *answers: tuple[int, Any]) -> None:
        self.answers = list(answers)
        self.calls: list[tuple[str, str, dict[str, Any]]] = []

    def request(self, method: str, url: str, **options: Any) -> urllib3.HTTPResponse:
        self.calls.append((method, url, options))
        status, body = self.answers.pop(0)
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        return urllib3.HTTPResponse(body=data, status=status)


SENT = (200, {"ok": True, "result": {"message_id": 31}})


def test_a_text_with_buttons_as_a_reply() -> None:
    pool = Script(SENT)
    rows = [[Button("Pursue", "pursue:1"), Button("Open", url="https://x.invalid")]]
    assert TelegramApi(TOKEN, pool).send(1, "Card", rows, reply_to=30) == 31
    body = pool.calls[0][2]["json"]
    assert "parse_mode" not in body  # the portal's words are never read as markup
    assert body["reply_parameters"] == {
        "message_id": 30,
        "allow_sending_without_reply": True,
    }
    assert body["reply_markup"] == {
        "inline_keyboard": [
            [
                {"text": "Pursue", "callback_data": "pursue:1"},
                {"text": "Open", "url": "https://x.invalid"},
            ]
        ]
    }


def test_a_file_is_uploaded_with_its_name() -> None:
    pool = Script(SENT)
    assert TelegramApi(TOKEN, pool).send_file(1, "A 1.zip", b"PK", reply_to=30) == 31
    method, url, options = pool.calls[0]
    assert (method, url.rsplit("/", 1)[1]) == ("POST", "sendDocument")
    fields = options["fields"]
    assert fields["document"] == ("A 1.zip", b"PK", "application/octet-stream")
    assert fields["chat_id"] == "1"
    assert json.loads(fields["reply_parameters"])["message_id"] == 30


def test_a_file_is_fetched_by_its_id() -> None:
    path = {"ok": True, "result": {"file_path": "documents/a b.pdf", "file_size": 4}}
    pool = Script((200, path), (200, b"%PDF"))
    assert TelegramApi(TOKEN, pool).download("F1") == b"%PDF"
    method, url, _ = pool.calls[1]
    assert method == "GET"
    assert url == f"https://api.telegram.org/file/bot{TOKEN}/documents/a%20b.pdf"
    with pytest.raises(TelegramError) as caught:
        TelegramApi(TOKEN, Script((200, path), (404, b""))).download("F1")
    assert caught.value.status == 404


def test_buttons_and_groups_are_asked_for_too() -> None:
    pool = Script((200, {"ok": True, "result": []}), (200, {"ok": True}))
    api = TelegramApi(TOKEN, pool)
    api.updates(0)
    api.answer_button("Q1")
    assert pool.calls[0][2]["json"]["allowed_updates"] == [
        "message",
        "callback_query",
        "my_chat_member",
    ]
    assert pool.calls[1][2]["json"] == {"callback_query_id": "Q1"}


def test_it_waits_when_telegram_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    waits: list[float] = []
    monkeypatch.setattr("time.sleep", waits.append)
    busy = (429, {"ok": False, "parameters": {"retry_after": 7}})
    assert TelegramApi(TOKEN, Script(busy, SENT)).send(1, "x") == 31
    with pytest.raises(TelegramError) as caught:
        TelegramApi(TOKEN, Script(busy, busy, busy, busy)).send(1, "x")
    assert (caught.value.status, caught.value.unsure) == (429, False)
    assert waits == [7] * 4


@pytest.mark.parametrize(
    ("error", "unsure"),
    [
        (urllib3.exceptions.ConnectTimeoutError(), False),
        (urllib3.exceptions.SSLError(), False),
        (urllib3.exceptions.ReadTimeoutError(None, "", ""), True),  # type: ignore[arg-type]
        (urllib3.exceptions.ProtocolError(), True),
    ],
)
def test_it_knows_whether_a_message_may_have_arrived(
    error: Exception, unsure: bool
) -> None:
    class Cut:
        def request(self, *args: object, **options: object) -> None:
            raise error

    with pytest.raises(TelegramError) as caught:
        TelegramApi(TOKEN, Cut()).send(1, "x")
    assert caught.value.unsure is unsure


@pytest.mark.parametrize(
    ("status", "unsure"), [(400, False), (403, False), (502, True), (504, True)]
)
def test_a_gateway_error_leaves_it_open(status: int, unsure: bool) -> None:
    with pytest.raises(TelegramError) as caught:
        TelegramApi(TOKEN, Script((status, b"<html>"))).send(1, "x")
    assert (caught.value.status, caught.value.unsure) == (status, unsure)
