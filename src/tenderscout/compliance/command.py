"""The words of `/comply`: which item, and its whole new status (§12.3, §14.3).

`<KEY> true|false|unknown|<figure> [dd/mm/yyyy] ["text"]`. The date and the text may come in any
order. Anything that is not clear raises NotClear, whose message is meant for the person.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from tenderscout.compliance.items import Answer, Item

MAX_TEXT = 120
MAX_FIGURE = Decimal(10) ** 16  # numeric(18,2)

_KEY = re.compile(r"[A-Z][A-Z0-9_]{1,59}")
_PART = re.compile(r'"([^"]*)"|([^\s"]+)')
_CURLY = str.maketrans({"“": '"', "”": '"', "„": '"'})  # typed by phones
_FIGURE = re.compile(r"(\d{1,3}(,\d{3})+|\d+)(\.\d{1,2})?")
_DATE = re.compile(r"\d{1,2}/\d{1,2}/\d{4}")
_LIKE_A_DATE = re.compile(r"\d+[/-]\d+[/-]\d+")
# An e-mail address, a telephone number, or the number of an ID or a certificate.
_PRIVATE = re.compile(r"@|\d{6,}|\d{3,4}[ -]\d{3}[ -]\d{3}")
_HELD = {"true": True, "false": False, "unknown": None}


class NotClear(ValueError):
    """The command cannot be carried out; the message says why."""


@dataclass(frozen=True)
class Status:
    """Everything the register keeps about an item. What is not given is empty."""

    held: bool | None = None
    number_value: Decimal | None = None
    text_value: str | None = None
    issued_on: date | None = None
    valid_until: date | None = None


def straight_quotes(line: str) -> str:
    """The line with the quotes that phones type made plain; every quote must be closed."""
    line = line.translate(_CURLY)
    if line.count('"') % 2:
        raise NotClear("Close the quotes around the text.")
    return line


def refuse_private(text: str) -> None:
    if _PRIVATE.search(text):
        raise NotClear(
            "The register keeps a status only: no contact details, ID or certificate numbers."
        )


def is_key(text: str) -> bool:
    return _KEY.fullmatch(text) is not None


def split_key(arguments: str) -> tuple[str, str]:
    """The item's key, and the rest of the line."""
    key, *rest = arguments.split(maxsplit=1)
    if not is_key(key.upper()):
        raise NotClear("A key has only letters, digits and _, like TAX_COMPLIANCE.")
    return key.upper(), "".join(rest).strip()


def parse_status(key: str, item: Item, rest: str, today: date) -> Status:
    """The new status of an item, from what follows its key."""
    words, text = _words_and_text(rest)
    value = words.pop(0).lower() if words else ""
    dates = [_date(word) for word in words if _LIKE_A_DATE.fullmatch(word)]
    others = [word for word in words if not _LIKE_A_DATE.fullmatch(word)]
    limits = [_figure(word) for word in others if _FIGURE.fullmatch(word)]
    if len(limits) < len(others):
        raise NotClear("Put a text in quotes.")
    if len(dates) > 1 or len(limits) > 1:
        raise NotClear("Give one date and one figure at most.")
    held, figure = _answer(key, item, value)
    if (dates or limits) and not held:
        raise NotClear("A date or a limit goes only with true.")
    if limits and not item.has_limit:
        raise NotClear(f"{key} takes no figure after true.")
    day = dates[0] if dates else None
    if item.dated_by_issue and day and day > today:
        raise NotClear(f"The date of {key} is its issue date: it cannot be later.")
    return Status(
        held=held,
        number_value=limits[0] if limits else figure,
        text_value=text,
        issued_on=day if item.dated_by_issue else None,
        valid_until=None if item.dated_by_issue else day,
    )


def _words_and_text(rest: str) -> tuple[list[str], str | None]:
    line = straight_quotes(rest)
    words, texts = [], []
    for part in _PART.finditer(line):
        if part[2] is None:
            texts.append(" ".join(part[1].split()))
        else:
            words.append(part[2])
    if len(texts) > 1:
        raise NotClear("Give one text at most.")
    text = texts[0] if texts else ""
    if len(text) > MAX_TEXT:
        raise NotClear(f"The text can have {MAX_TEXT} characters at most.")
    refuse_private(text)
    return words, text or None


def _answer(key: str, item: Item, value: str) -> tuple[bool | None, Decimal | None]:
    if value in _HELD and (item.answer is not Answer.FIGURE or value == "unknown"):
        return _HELD[value], None
    if _FIGURE.fullmatch(value) and item.answer is not Answer.STATUS:
        return None, _figure(value)
    raise NotClear(f"{key} needs {item.answer.value}.")


def _figure(word: str) -> Decimal:
    number = Decimal(word.replace(",", ""))
    if number >= MAX_FIGURE:
        raise NotClear("That figure is too large.")
    return number


def _date(word: str) -> date:
    try:
        if not _DATE.fullmatch(word):
            raise ValueError
        return datetime.strptime(word, "%d/%m/%Y").date()  # noqa: DTZ007 - a day, not a moment
    except ValueError:
        raise NotClear(f"{word} is not a date like 30/06/2027.") from None
