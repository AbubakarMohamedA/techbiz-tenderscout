"""A stand-in for the Bot API that keeps what was sent, and the updates Telegram would give."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import timedelta
from typing import Any

from django.utils import timezone

from tenderscout.telegram.api import Buttons, TelegramApi, TelegramError
from tests.db.factories import make_tender

OWNER, STRANGER = 4242, 999

type Ask = Callable[..., list[str]]
type Refuse = Callable[[str, str], TelegramError | None]


class FakeApi(TelegramApi):
    def __init__(self, *rounds: list[dict[str, Any]]) -> None:
        self.rounds = list(rounds)
        self.sent: list[tuple[int, str]] = []
        self.buttons: list[Buttons] = []  # of each text in `sent`
        self.files: list[tuple[str, bytes]] = []
        self.replies: list[int | None] = []  # what each file is a reply to
        self.left: list[int] = []
        self.offsets: list[int] = []
        self.answered: list[str] = []
        self.pinned: list[int] = []
        self.unpinned: list[int] = []
        self.uploads: dict[str, bytes] = {}
        # (method, text or file name) -> the error of that call
        self.refuse: Refuse = lambda method, what: None

    def _try(self, method: str, what: str) -> None:
        if error := self.refuse(method, what):
            raise error

    def updates(self, offset: int) -> list[dict[str, Any]]:
        self.offsets.append(offset)
        return self.rounds.pop(0) if self.rounds else []

    def username(self) -> str:
        return "x_bot"

    def send(
        self,
        chat_id: int,
        text: str,
        buttons: Buttons = (),
        reply_to: int | None = None,
    ) -> int:
        self._try("send", text)
        self.sent.append((chat_id, text))
        self.buttons.append(buttons)
        return 100 + len(self.sent)

    def send_file(
        self, chat_id: int, name: str, data: bytes, reply_to: int | None = None
    ) -> int:
        self._try("send_file", name)
        self.files.append((name, data))
        self.replies.append(reply_to)
        return 500 + len(self.files)

    def answer_button(self, button_id: str) -> None:
        self._try("answer_button", button_id)
        self.answered.append(button_id)

    def pin(self, chat_id: int, message_id: int) -> None:
        self._try("pin", str(message_id))
        self.pinned.append(message_id)

    def unpin(self, chat_id: int, message_id: int) -> None:
        self._try("unpin", str(message_id))
        self.unpinned.append(message_id)

    def download(self, file_id: str) -> bytes:
        self._try("download", file_id)
        return self.uploads[file_id]

    def leave(self, chat_id: int) -> None:
        self.left.append(chat_id)

    def show_commands(self, commands: dict[str, str]) -> None:
        pass

    @property
    def texts(self) -> list[str]:
        return [text for _, text in self.sent]


def said(text: str, sender: int = OWNER, kind: str = "private") -> dict[str, Any]:
    chat = {"id": sender, "type": kind}
    message = {"from": {"id": sender}, "chat": chat, "text": text}
    return {"update_id": 10, "message": message}


def pressed(data: str, sender: int = OWNER, kind: str = "private") -> dict[str, Any]:
    query = {
        "id": "press-1",
        "from": {"id": sender},
        "message": {"chat": {"id": sender, "type": kind}},
        "data": data,
    }
    return {"update_id": 10, "callback_query": query}


def gave(
    name: str, caption: str = "", sender: int = OWNER, size: int = 10
) -> dict[str, Any]:
    """A file sent to the bot. Its file ID is its name."""
    update = said("", sender)
    message = update["message"]
    del message["text"]
    message["document"] = {"file_id": name, "file_name": name, "file_size": size}
    if caption:
        message["caption"] = caption
    return update


def datas(rows: Sequence[Sequence[Any]]) -> list[str]:
    """The data or address of every button."""
    return [button.data or button.url for row in rows for button in row]


def software(**values: Any) -> Any:
    soon = timezone.now() + timedelta(days=5)
    return make_tender(
        **({"is_software": True, "closing_at": soon, "tender_ref": "A/1"} | values)
    )
