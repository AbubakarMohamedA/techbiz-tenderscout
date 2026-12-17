"""The board as plain text: the post in Telegram, the answer to `/deadlines`, and the text part of the
e-mail (§14.7)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from django.utils import timezone

from tenderscout.board.read import Board, open_tenders, read_board
from tenderscout.board.rows import Row
from tenderscout.classify.possible import PossibleTender
from tenderscout.facts.deadlines import DATE_MISSING
from tenderscout.facts.display import board_text
from tenderscout.notify.subject import one_line, short
from tenderscout.telegram.messages import Message, pages, say

CALLS = "Supplier registration calls open"


def title(board: Board) -> str:
    """Deadline Board — Wed 09 Dec 2026 — 6 open tenders, next closes Fri 11 Dec 10:30"""
    text = (
        f"Deadline Board — {board.night:%a %d %b %Y} — {open_tenders(len(board.rows))}"
    )
    if board.rows and (first := board.rows[0].closing):
        text += f", next closes {timezone.localtime(first):%a %d %b %H:%M}"
    return text


def deadlines(_: str) -> list[Message]:
    """`/deadlines`: the whole board as it is now. The bot divides it into messages."""
    return say(whole_text(read_board()))


def whole_text(board: Board) -> str:
    sections = [
        (CALLS, map(_row, board.calls)),
        ("Open tenders, the first to close on top", map(_row, board.rows)),
        ("Best chances", (f"{b.score} · {b.row.name}" for b in board.chances)),
        ("Submitted bids", map(_short, board.submitted)),
        ("Off the board", (f"{one.about}: {one.reason}" for one in board.gone)),
        ("Compliance warnings", board.compliance),
        ("Possible software tenders, please check", map(_possible, board.possible)),
        ("Skipped", map(_short, board.skipped)),
    ]
    blocks = _head(board)
    for heading, lines in sections:
        found = list(lines)
        blocks += [heading.upper(), *found] if found else []
    if board.nothing_to_build:
        blocks.append(nothing_to_build(board))
    return "\n\n".join(blocks)


def short_text(board: Board) -> str:
    """One message, so that it can be pinned: as many rows as fit, the first to close on top."""
    blocks = [f"REGISTRATION CALL\n{_row(row)}" for row in board.calls]
    blocks += [_row(row) for row in board.rows]
    shown = len(blocks)
    while True:
        rest = len(blocks) - shown
        foot = f"{rest} more: /deadlines" if rest else "Best chances: /top"
        text = "\n\n".join([*_head(board), *blocks[:shown], foot])
        if shown == 0 or len(pages(text)) == 1:
            return text
        shown -= 1


def nothing_to_build(board: Board) -> str:
    count = board.nothing_to_build
    what = "1 open tender has" if count == 1 else f"{count} open tenders have"
    return f"{what} nothing to build and will be in the weekly digest."


def _head(board: Board) -> list[str]:
    return [title(board), board.tonight, *(f"⚠ {line}" for line in board.unread)]


def _row(row: Row) -> str:
    number = f"{row.number}. " if row.number else ""
    when = " · ".join(filter(None, [row.closes, row.left]))
    lines = [
        f"{number}{when}",
        f"{row.ref} | {row.title}",
        f"{row.entity} · {row.method} · Submit: {row.submission}",
        f"{row.verdict} · {row.score} · {row.decision}",
        ", ".join(row.marks),
        f"Closing date was {row.was}" if row.was else "",
        "The sources disagree: this is the earliest date" if row.conflict else "",
        f"Our registration: {row.registration}" if row.registration else "",
        row.event,
        *row.lots,
        *row.warnings,
        f"/tender {row.tender_id}",
    ]
    return _lines(lines)


def _short(row: Row) -> str:
    return _lines(
        [f"{row.ref} | {row.title}", f"{row.closes} · /tender {row.tender_id}"]
    )


def _possible(one: PossibleTender) -> str:
    closes = board_text(one.closing_at) if one.closing_at else DATE_MISSING
    about: Sequence[str] = [one_line(one.reference or ""), short(one.title)]
    return _lines(
        [
            " | ".join(filter(None, about)),
            f"{closes} · {one.confidence:.0%} likely",
            one_line(one.reason),
            f"/promote {one.tender_id}",
        ]
    )


def _lines(lines: Iterable[str]) -> str:
    return "\n".join(line for line in lines if line)
