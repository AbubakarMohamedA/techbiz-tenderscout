"""Cuts sections into overlapping pieces for search and for Claude (§6.3 step 5).

Pieces are made of whole lines, so each knows its first and last page. Tokens are counted as four
characters each: close enough for English, and it needs no model on the worker.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from tenderscout.documents.sections import Line, Section

CHUNK_TOKENS = 1000
OVERLAP_SHARE = 0.15
CHARS_PER_TOKEN = 4
_SIZE = CHUNK_TOKENS * CHARS_PER_TOKEN
_OVERLAP = int(_SIZE * OVERLAP_SHARE)


@dataclass(frozen=True)
class ChunkText:
    section: str | None
    page_from: int
    page_to: int
    text: str


def make_chunks(sections: Sequence[Section]) -> list[ChunkText]:
    return [chunk for section in sections for chunk in _cut(section)]


def _cut(section: Section) -> Iterator[ChunkText]:
    lines = [piece for line in section.lines for piece in _pieces(line)]
    held: list[Line] = []
    for line in lines:
        if held and _length([*held, line]) > _SIZE:
            yield _chunk(section, held)
            held = _tail(held)
        held.append(line)
    if held:
        yield _chunk(section, held)


def _pieces(line: Line) -> Iterator[Line]:
    """The line, cut between words into parts no longer than the overlap if it is longer than
    that: so a table row or a page without line breaks overlaps like other text."""
    rest = line.text
    while len(rest) > _OVERLAP:
        at = rest.rfind(" ", 1, _OVERLAP + 1)
        at = at if at > 0 else _OVERLAP
        yield Line(line.page, rest[:at])
        rest = rest[at:].lstrip()
    if rest:
        yield Line(line.page, rest)


def _tail(lines: Sequence[Line]) -> list[Line]:
    """The last lines that fit in the overlap."""
    tail: list[Line] = []
    for line in reversed(lines):
        if _length([line, *tail]) > _OVERLAP:
            break
        tail.insert(0, line)
    return tail


def _length(lines: Sequence[Line]) -> int:
    return sum(len(line.text) + 1 for line in lines) - 1


def _chunk(section: Section, lines: Sequence[Line]) -> ChunkText:
    text = "\n".join(line.text for line in lines)
    return ChunkText(section.title, lines[0].page, lines[-1].page, text)
