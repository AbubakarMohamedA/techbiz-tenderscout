"""The bot's loop: answer the owner, ignore everybody else, send what waits, and report each
finished FR.

It asks Telegram for messages (long polling), so it needs no public address (ADR 0050).
"""

from __future__ import annotations

import logging
import secrets
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, NoReturn

from django.db import Error as DatabaseFailure
from django.db import close_old_connections
from django.utils import timezone

from common.logging import log_event
from tenderscout.telegram.api import TelegramApi, TelegramError
from tenderscout.telegram.commands import LATER, commands, help_text, later, press
from tenderscout.telegram.intake import FileIntake
from tenderscout.telegram.messages import Message, pages, say
from tenderscout.telegram.outbox import REFUSED, deliver_waiting
from tenderscout.telegram.progress import done, read_registers, summary

HELP = help_text(commands(str, say))
UNKNOWN = "I do not know that command. /help shows what works now."
NOT_A_FILE = "Send it as a file, not as a photo or video: Telegram changes those."
RETRY_S = 30
EVENING = 18  # o'clock, for the daily progress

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
        now = timezone.localtime()  # the greeting counts as this evening's report
        self._evening = now.date() if now.hour >= EVENING else None
        self._intake = FileIntake(api)
        self._commands = commands(
            lambda: summary(read_registers(registers)), self._intake.command
        )

    def _handle(self, update: dict[str, Any]) -> None:
        if joined := update.get("my_chat_member"):
            status = (joined.get("new_chat_member") or {}).get("status")
            if status not in ("left", "kicked"):
                self._in_private(joined.get("chat") or {})
            return
        query = update.get("callback_query")
        message = (query or update).get("message") or {}
        if not self._in_private(message.get("chat") or {}):
            return
        sender = ((query or message).get("from") or {}).get("id")
        if sender != self._owner:
            log_event(logger, "telegram.stranger_ignored")
        elif query:
            self._reply(lambda: press(str(query.get("data") or "")))
            self._stop_spinner(str(query["id"]))
        else:
            self._reply(lambda: self._answer(message))

    def _in_private(self, chat: dict[str, Any]) -> bool:
        """Only there does the bot answer. It leaves every other chat."""
        if chat.get("type") == "private":
            return True
        log_event(logger, "telegram.group_left")
        if "id" in chat:
            self._api.leave(chat["id"])
        return False

    def _answer(self, message: dict[str, Any]) -> list[Message]:
        if document := message.get("document"):
            name, arguments = _command(message.get("caption") or "")
            return self._intake.file(document, arguments if name == "intake" else "")
        if message.get("photo") or message.get("video"):
            return say(NOT_A_FILE)
        name, arguments = _command(message.get("text") or "")
        if name in ("start", "help"):
            return say(HELP)
        if name in LATER:
            return say(later(name))
        command = self._commands.get(name)
        return command.run(arguments) if command else say(UNKNOWN)

    def _reply(self, run: Callable[[], list[Message]]) -> None:
        """A command that fails is said and logged, and the bot goes on."""
        try:
            messages = run()
        except TelegramError:
            raise
        except Exception as error:
            log_event(logger, "telegram.command_failed", level=logging.ERROR, exc=error)
            messages = say(f"That did not work ({type(error).__name__}).")
        for message in messages:
            self._send(message)

    def _send(self, message: Message) -> None:
        *first, last = pages(message.text)
        for text in first:
            self._api.send(self._owner, text)
        self._api.send(self._owner, last, message.buttons)
        for file in message.files:
            self._api.send_file(self._owner, file.name, file.data)

    def _stop_spinner(self, button_id: str) -> None:
        try:
            self._api.answer_button(button_id)
        except TelegramError as error:  # it is too old; what it asked is done
            log_event(logger, "telegram.button_unanswered", status=error.status)

    def _report_finished(self) -> None:
        items = read_registers(self._registers)
        for code in sorted(done(items) - self._done):
            self._api.send(
                self._owner,
                f"✅ {code} finished: {items[code].title}\n\n{summary(items)}",
            )
            self._done.add(code)

    def _report_evening(self) -> None:
        """The progress, once a day until every part is built (Appendix J.4)."""
        now = timezone.localtime()
        if now.hour < EVENING or self._evening == now.date():
            return
        items = read_registers(self._registers)
        if len(done(items)) < len(items):
            self._api.send(self._owner, summary(items))
        self._evening = now.date()

    def greet(self) -> None:
        about = {name: command.about for name, command in self._commands.items()}
        self._api.show_commands(about | {"help": "What this bot can do now"})
        text = summary(read_registers(self._registers))
        self._api.send(self._owner, f"TenderScout is online.\n\n{text}")

    def step(self) -> None:
        """One round: wait for messages, answer them, send what waits and what was finished."""
        for update in self._api.updates(self._offset):
            self._offset = (
                update["update_id"] + 1
            )  # a message that fails is not retried
            self._handle(update)
        self._report_finished()
        self._report_evening()
        deliver_waiting(self._api, self._owner)

    def _try(self, action: Callable[[], None]) -> None:
        close_old_connections()  # the database may have been restarted since the last round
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
        except DatabaseFailure as exc:
            log_event(
                logger, "telegram.database_failed", level=logging.WARNING, exc=exc
            )
            time.sleep(RETRY_S)

    def run(self) -> NoReturn:
        self._try(self.greet)
        while True:
            self._try(self.step)


def _command(text: str) -> tuple[str, str]:
    """`/Pack@x_bot 12` -> ("pack", "12"); ("", "") when it is not a command."""
    word, *rest = text.split(maxsplit=1) or [""]
    if not word.startswith("/"):
        return "", ""
    return word[1:].split("@")[0].lower(), rest[0].strip() if rest else ""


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
