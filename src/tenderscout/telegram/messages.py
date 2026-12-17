"""What the bot says: plain text, with buttons and files. Telegram takes 4096 characters a message."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from tenderscout.telegram.api import MAX_TEXT, Button, Buttons

CUT = "…"


@dataclass(frozen=True)
class File:
    name: str
    data: bytes


@dataclass(frozen=True)
class Message:
    text: str
    buttons: Buttons = ()
    files: Sequence[File] = ()


def say(text: str) -> list[Message]:
    return [Message(text)]


def pages(text: str) -> list[str]:
    """The text in pieces that Telegram takes, divided between lines."""
    found: list[str] = []
    for line in _lines(text):
        if found and _length(f"{found[-1]}\n{line}") <= MAX_TEXT:
            found[-1] += f"\n{line}"
        else:
            found.append(line)
    return found


def cut(text: str) -> str:
    """As much of the text as one message holds."""
    first, *rest = pages(text)
    if not rest:
        return first
    while _length(first + CUT) > MAX_TEXT:
        first = first[:-1]
    return first + CUT


def decision_buttons(tender_id: int, number: int | None = None) -> list[Button]:
    """`number`: the tender's place in a list, when one message has the buttons of several."""
    which = f"{number} " if number else ""
    return [
        Button(f"✅ {which}Pursue", f"pursue:{tender_id}"),
        Button(f"⏭ {which}Skip", f"skip:{tender_id}"),
    ]


def _lines(text: str) -> Iterator[str]:
    """The lines, with one that is too long for a message divided."""
    for line in text.split("\n"):
        rest = line
        while _length(rest) > MAX_TEXT:
            yield rest[: MAX_TEXT // 2]
            rest = rest[MAX_TEXT // 2 :]
        yield rest


def _length(text: str) -> int:
    """Telegram counts UTF-16 units: most emoji are two."""
    return len(text.encode("utf-16-le")) // 2
