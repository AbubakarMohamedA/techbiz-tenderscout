"""Split an input that is over LLM_MAX_INPUT_TOKENS into several tasks (§5.4.1). Nothing is left
out and nothing is sent twice: the parts put together are the whole text."""

from __future__ import annotations

from collections.abc import Iterable, Iterator

from tenderscout.llm.client import BYTES_PER_TOKEN, estimate_tokens
from tenderscout.llm.errors import InputTooLarge
from tenderscout.llm.kinds import Piece

# Room for the tags around the documents and for the hint a JSON retry adds.
RESERVE_TOKENS = 250
MIN_PIECE_TOKENS = 100  # with less room than this, splitting makes no sense
BREAKS = ("\n\n", "\n", " ")


def split(pieces: Iterable[Piece], room: int) -> list[list[Piece]]:
    """Groups of pieces that each fit into `room` tokens, in order. A group ends at the end of a
    section where possible. `room` is what the system prompt and the question leave."""
    room -= RESERVE_TOKENS
    if room < MIN_PIECE_TOKENS:
        raise InputTooLarge("the instruction leaves no room under LLM_MAX_INPUT_TOKENS")
    groups: list[list[Piece]] = [[]]
    for piece in (part for whole in pieces for part in _parts(whole, room)):
        if _size([*groups[-1], piece]) > room:
            tail = _unfinished_section(groups[-1], piece)
            if not tail or _size([*tail, piece]) > room:
                tail = []
            groups[-1] = groups[-1][: len(groups[-1]) - len(tail)]
            groups.append(tail)
        groups[-1].append(piece)
    return [group for group in groups if group]


def _size(pieces: list[Piece]) -> int:
    return sum(estimate_tokens(piece.render()) + 1 for piece in pieces)


def _unfinished_section(group: list[Piece], following: Piece) -> list[Piece]:
    """The end of the group that belongs to the same section as the piece that follows, unless
    that is the whole group."""
    section = following.chunk.section
    start = len(group)
    while section and start and group[start - 1].chunk.section == section:
        start -= 1
    return group[start:] if start else []


def _parts(piece: Piece, room: int) -> Iterator[Piece]:
    if _size([piece]) <= room:
        yield piece
        return
    text = piece.chunk.text
    end = len(text) if piece.end is None else piece.end
    # What the tag and the label take; escaping a closing tag adds a few bytes at most.
    frame = estimate_tokens(Piece(piece.chunk, 0, 0).render()) + 1
    start = piece.start
    while start < end:
        stop = min(end, _cut(text, start, (room - frame) * BYTES_PER_TOKEN))
        yield Piece(piece.chunk, start, stop)
        start = stop


def _cut(text: str, start: int, max_bytes: int) -> int:
    """The last paragraph end, line end or space within `max_bytes`, or else a hard cut."""
    if max_bytes < BYTES_PER_TOKEN * MIN_PIECE_TOKENS // 2:
        raise InputTooLarge(
            "the source label leaves no room under LLM_MAX_INPUT_TOKENS"
        )
    # One character is at least one byte, so this slice holds the longest possible part.
    window = text[start : start + max_bytes]
    for closing in ("</chunk", "</documents"):
        max_bytes -= 3 * window.count(closing)  # "<" becomes "&lt;"
    fits = window.encode()[:max_bytes].decode(errors="ignore")
    if len(fits) < len(window) or start + len(window) < len(text):
        for mark in BREAKS:
            at = fits.rfind(mark, len(fits) // 2)
            if at >= 0:
                return start + at + len(mark)
    return start + len(fits)
