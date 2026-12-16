"""The Bot API calls, with a stand-in for the network."""

from __future__ import annotations

import json
import traceback
from typing import Any

import pytest
import urllib3

from tenderscout.telegram.api import MAX_TEXT, TelegramApi, TelegramError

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
