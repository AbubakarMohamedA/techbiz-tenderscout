"""The bot's loop: answer the owner, ignore everybody else, and report each finished FR.

It asks Telegram for messages (long polling), so it needs no public address (ADR 0050).
"""

from __future__ import annotations

import logging
import secrets
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, NoReturn

from common.logging import log_event
from tenderscout.telegram.api import TelegramApi, TelegramError
from tenderscout.telegram.progress import done, read_registers, summary

COMMANDS = {
    "buildprogress": "How far the bot is built",
    "help": "What this bot can do now",
}
HELP = (
    "TenderScout, test version. It can now:\n"
    "/buildprogress - show how far the bot is built\n"
    "/help - show this message\n\n"
    "It also tells you when a part is finished. Tender alerts and the other commands "
    "are still being built."
)
UNKNOWN = "That is not available yet. /help shows what works now."
RETRY_S = 30
REFUSED = (401, 404)  # the token is wrong or was revoked

logger = logging.getLogger("tenderscout.telegram")


class Bot:
    def __init__(
        self, api: TelegramApi, owner_id: int, registers: Sequence[Path]
    ) -> None:
        self._api = api
        self._owner = owner_id
        self._registers = registers
        self._offset = 0
        self._done = done(read_registers(registers))

    def _answer(self, text: str) -> str:
        word = text.split(maxsplit=1)[0].split("@")[0].lower() if text.strip() else ""
        if word == "/buildprogress":
            return summary(read_registers(self._registers))
        return HELP if word in ("/start", "/help") else UNKNOWN

    def _handle(self, update: dict[str, Any]) -> None:
        message = update.get("message") or {}
        chat = message.get("chat") or {}
        sender = (message.get("from") or {}).get("id")
        if chat.get("type") != "private":
            log_event(logger, "telegram.group_left")
            if "id" in chat:
                self._api.leave(chat["id"])
        elif sender != self._owner:
            log_event(logger, "telegram.stranger_ignored")
        else:
            self._api.send(self._owner, self._answer(message.get("text") or ""))

    def _report_finished(self) -> None:
        items = read_registers(self._registers)
        for code in sorted(done(items) - self._done):
            self._api.send(
                self._owner,
                f"✅ {code} finished: {items[code].title}\n\n{summary(items)}",
            )
            self._done.add(code)

    def greet(self) -> None:
        self._api.show_commands(COMMANDS)
        text = summary(read_registers(self._registers))
        self._api.send(self._owner, f"TenderScout is online.\n\n{text}")

    def step(self) -> None:
        """One round: wait for messages, answer them, report what was finished."""
        for update in self._api.updates(self._offset):
            self._offset = (
                update["update_id"] + 1
            )  # a message that fails is not retried
            self._handle(update)
        self._report_finished()

    def _try(self, action: Callable[[], None]) -> None:
        try:
            action()
        except TelegramError as exc:
            if exc.status in REFUSED:
                raise
            log_event(
                logger, "telegram.failed", level=logging.WARNING, status=exc.status
            )
            time.sleep(RETRY_S)
        except OSError as exc:  # the register is being rewritten
            log_event(logger, "telegram.register_unreadable", exc=exc)
            time.sleep(RETRY_S)

    def run(self) -> NoReturn:
        self._try(self.greet)
        while True:
            self._try(self.step)


def find_owner(api: TelegramApi, say: Callable[[str], object], rounds: int = 24) -> int:
    """The Telegram user ID of whoever opens the link shown on this screen and presses Start.

    Pressing Start sends the link's code, so a stranger who finds the bot is not taken."""
    code = secrets.token_hex(4)
    say(f"https://t.me/{api.username()}?start={code}")
    offset = 0
    for _ in range(rounds):
        for update in api.updates(offset):
            offset = update["update_id"] + 1
            message = update.get("message") or {}
            private = (message.get("chat") or {}).get("type") == "private"
            if private and (message.get("text") or "").strip() == f"/start {code}":
                return int(message["from"]["id"])
    raise TimeoutError("The code did not arrive")
