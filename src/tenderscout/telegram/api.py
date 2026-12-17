"""The few Telegram Bot API calls the bot makes.

The token is part of every URL, so neither a URL nor an error text from the HTTP library ever
leaves this module: a failure is a TelegramError with a status code only.
"""

from __future__ import annotations

import json
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import urllib3
from urllib3.exceptions import (
    ConnectTimeoutError,
    HTTPError,
    NewConnectionError,
    SSLError,
)

API = "https://api.telegram.org"
POLL_S = 25
TRANSFER_S = 5 * 60  # Telegram answers an upload once it has stored the file
MAX_TEXT = 4096
MAX_TRIES, MAX_WAIT_S = 4, 60  # when Telegram is busy, and says how long to wait
_TIMEOUT_S = 10
_OK, _BUSY = 200, 429
_GATEWAY = (502, 504)  # no word from Telegram itself
_NEVER_SENT = (ConnectTimeoutError, NewConnectionError, SSLError)


class TelegramError(Exception):
    """A call failed. `status` is Telegram's HTTP status; 0 means no answer came. `unsure`: the
    message may have arrived all the same."""

    def __init__(self, status: int, *, unsure: bool = False) -> None:
        super().__init__(f"Telegram call failed ({status})")
        self.status = status
        self.unsure = unsure


@dataclass(frozen=True)
class Button:
    """With `data` it comes back to the bot, with `url` it opens a page."""

    label: str
    data: str = ""  # at most 64 bytes
    url: str = ""

    def as_json(self) -> dict[str, str]:
        target = {"url": self.url} if self.url else {"callback_data": self.data}
        return {"text": self.label} | target


type Buttons = Sequence[Sequence[Button]]


class TelegramApi:
    def __init__(self, token: str, pool: Any = None) -> None:
        self._token = token
        self._pool = pool or urllib3.PoolManager(retries=False)

    def _request(self, method: str, url: str, wait_s: int = 0, **options: Any) -> Any:
        """The response; when Telegram is busy, after the wait it asks for."""
        timeout = urllib3.Timeout(connect=_TIMEOUT_S, read=_TIMEOUT_S + wait_s)
        for tries_left in reversed(range(MAX_TRIES)):
            try:
                response = self._pool.request(method, url, timeout=timeout, **options)
            except HTTPError as error:
                unsure = not isinstance(error, _NEVER_SENT)
                # `from None`: the cause would carry the URL.
                raise TelegramError(0, unsure=unsure) from None
            if response.status != _BUSY or not tries_left:
                break
            time.sleep(_asked_wait(response))
        return response

    def _call(
        self,
        method: str,
        wait_s: int = 0,
        file: tuple[str, bytes] | None = None,
        **body: object,
    ) -> Any:
        options: dict[str, Any] = {"json": body}
        if file:
            fields: dict[str, Any] = {k: json.dumps(v) for k, v in body.items()}
            fields["document"] = (*file, "application/octet-stream")
            options = {"fields": fields}
        url = f"{API}/bot{self._token}/{method}"
        response = self._request("POST", url, wait_s, **options)
        answer = _answer(response) if response.status == _OK else None
        if not isinstance(answer, dict) or answer.get("ok") is not True:
            unsure = response.status in (_OK, *_GATEWAY)
            raise TelegramError(response.status, unsure=unsure)
        return answer.get("result")

    def updates(self, offset: int) -> list[dict[str, Any]]:
        """New messages, waiting up to POLL_S for one."""
        result = self._call(
            "getUpdates",
            wait_s=POLL_S,
            offset=offset,
            timeout=POLL_S,
            allowed_updates=["message", "callback_query", "my_chat_member"],
        )
        return list(result or [])

    def username(self) -> str:
        return str(self._call("getMe")["username"])

    def send(
        self,
        chat_id: int,
        text: str,
        buttons: Buttons = (),
        reply_to: int | None = None,
    ) -> int:
        """The new message's ID. The text is plain: it quotes portals, whose words may look like
        markup."""
        more = _reply(reply_to)
        if buttons:
            rows = [[button.as_json() for button in row] for row in buttons]
            more["reply_markup"] = {"inline_keyboard": rows}
        result = self._call(
            "sendMessage",
            chat_id=chat_id,
            text=text[:MAX_TEXT],
            link_preview_options={"is_disabled": True},
            **more,
        )
        return int(result.get("message_id", 0))

    def send_file(
        self, chat_id: int, name: str, data: bytes, reply_to: int | None = None
    ) -> int:
        """At most 50 MB."""
        more = _reply(reply_to)
        result = self._call(
            "sendDocument", TRANSFER_S, (name, data), chat_id=chat_id, **more
        )
        return int(result.get("message_id", 0))

    def pin(self, chat_id: int, message_id: int) -> None:
        """Without a sound: the message itself has just made one."""
        self._call(
            "pinChatMessage",
            chat_id=chat_id,
            message_id=message_id,
            disable_notification=True,
        )

    def unpin(self, chat_id: int, message_id: int) -> None:
        self._call("unpinChatMessage", chat_id=chat_id, message_id=message_id)

    def answer_button(self, button_id: str) -> None:
        """Stops the button's spinner."""
        self._call("answerCallbackQuery", callback_query_id=button_id)

    def download(self, file_id: str) -> bytes:
        """A file that was sent to the bot, at most 20 MB."""
        path = quote(str(self._call("getFile", file_id=file_id)["file_path"]))
        url = f"{API}/file/bot{self._token}/{path}"
        response = self._request("GET", url, TRANSFER_S)
        if response.status != _OK:
            raise TelegramError(response.status)
        return bytes(response.data)

    def leave(self, chat_id: int) -> None:
        self._call("leaveChat", chat_id=chat_id)

    def show_commands(self, commands: dict[str, str]) -> None:
        self._call(
            "setMyCommands",
            commands=[
                {"command": name, "description": text}
                for name, text in commands.items()
            ],
        )


def _answer(response: Any) -> Any:
    try:
        return response.json()
    except ValueError:
        return None


def _asked_wait(response: Any) -> int:
    answer = _answer(response)
    asked = answer.get("parameters", {}) if isinstance(answer, dict) else {}
    return min(MAX_WAIT_S, int(asked.get("retry_after", 1)))


def _reply(to: int | None) -> dict[str, Any]:
    if to is None:
        return {}
    # The owner may have deleted the first message: what follows still has to arrive.
    reply = {"message_id": to, "allow_sending_without_reply": True}
    return {"reply_parameters": reply}
