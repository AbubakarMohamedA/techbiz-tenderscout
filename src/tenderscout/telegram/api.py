"""The few Telegram Bot API calls the bot makes.

The token is part of every URL, so neither a URL nor an error text from the HTTP library ever
leaves this module: a failure is a TelegramError with a status code only.
"""

from __future__ import annotations

from typing import Any

import urllib3

API = "https://api.telegram.org"
POLL_S = 25
MAX_TEXT = 4096
_TIMEOUT_S = 10
_OK = 200


class TelegramError(Exception):
    """A call failed. `status` is Telegram's HTTP status; 0 means no answer came."""

    def __init__(self, status: int) -> None:
        super().__init__(f"Telegram call failed ({status})")
        self.status = status


class TelegramApi:
    def __init__(self, token: str, pool: Any = None) -> None:
        self._token = token
        self._pool = pool or urllib3.PoolManager(retries=False)

    def _call(self, method: str, wait_s: int = 0, **body: object) -> Any:
        try:
            response = self._pool.request(
                "POST",
                f"{API}/bot{self._token}/{method}",
                json=body,
                timeout=urllib3.Timeout(connect=_TIMEOUT_S, read=_TIMEOUT_S + wait_s),
            )
            answer = response.json() if response.status == _OK else {}
        except urllib3.exceptions.HTTPError, ValueError:
            raise TelegramError(0) from None  # the cause would carry the URL
        if not isinstance(answer, dict) or answer.get("ok") is not True:
            raise TelegramError(response.status)
        return answer.get("result")

    def updates(self, offset: int) -> list[dict[str, Any]]:
        """New messages, waiting up to POLL_S for one."""
        result = self._call(
            "getUpdates",
            wait_s=POLL_S,
            offset=offset,
            timeout=POLL_S,
            allowed_updates=["message"],
        )
        return list(result or [])

    def username(self) -> str:
        return str(self._call("getMe")["username"])

    def send(self, chat_id: int, text: str) -> None:
        self._call(
            "sendMessage",
            chat_id=chat_id,
            text=text[:MAX_TEXT],
            link_preview_options={"is_disabled": True},
        )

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
