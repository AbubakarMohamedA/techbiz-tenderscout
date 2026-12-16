"""Chunks: one section each, about 1,000 tokens, 15% overlap, with the pages they come from."""

from __future__ import annotations

import pytest

from tenderscout.documents.chunks import make_chunks
from tenderscout.documents.sections import Line, Section

pytestmark = pytest.mark.fr("FR-019")

CHUNK, OVERLAP = 4000, 600  # characters: 1,000 and 150 tokens of about four


def _lines(count: int, per_page: int = 50) -> list[Line]:
    return [Line(n // per_page + 1, f"line {n:04d} " + "x" * 89) for n in range(count)]


def test_a_short_section_is_one_chunk_with_its_pages() -> None:
    section = Section("Price Schedule", [Line(7, "PRICE SCHEDULE"), Line(8, "Item 1")])
    [chunk] = make_chunks([section])
    assert (chunk.section, chunk.page_from, chunk.page_to) == ("Price Schedule", 7, 8)
    assert chunk.text == "PRICE SCHEDULE\nItem 1"


def test_a_chunk_never_holds_two_sections() -> None:
    sections = [Section("A", [Line(1, "a")]), Section("B", [Line(1, "b")])]
    assert [(c.section, c.text) for c in make_chunks(sections)] == [
        ("A", "a"),
        ("B", "b"),
    ]


def test_long_sections_are_cut_to_size_with_15_percent_overlap() -> None:
    lines = _lines(200)
    chunks = make_chunks([Section("S", lines)])
    assert all(len(c.text) <= CHUNK for c in chunks)
    assert all(len(c.text) > CHUNK * 0.9 for c in chunks[:-1])
    for before, after in zip(chunks, chunks[1:], strict=False):
        shared = [x for x in after.text.split("\n") if x in before.text.split("\n")]
        assert OVERLAP * 0.8 <= len("\n".join(shared)) <= OVERLAP
        assert before.text.endswith("\n".join(shared))
    assert {x for c in chunks for x in c.text.split("\n")} == {x.text for x in lines}


def test_page_numbers_are_those_of_the_first_and_last_line() -> None:
    lines = _lines(200)
    page_of = {line.text: line.page for line in lines}
    for chunk in make_chunks([Section("S", lines)]):
        own = chunk.text.split("\n")
        assert (chunk.page_from, chunk.page_to) == (page_of[own[0]], page_of[own[-1]])


def test_a_line_longer_than_a_chunk_is_cut_and_nothing_is_lost() -> None:
    words = [f"w{n}" for n in range(3000)]
    chunks = make_chunks([Section(None, [Line(3, " ".join(words))])])
    assert len(chunks) > 1
    assert all(len(c.text) <= CHUNK for c in chunks)
    assert {w for c in chunks for w in c.text.split()} == set(words)
    assert {(c.page_from, c.page_to) for c in chunks} == {(3, 3)}


def test_no_text_gives_no_chunks() -> None:
    assert make_chunks([]) == []
