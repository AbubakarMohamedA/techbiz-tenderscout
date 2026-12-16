"""Cuts a document into its sections (§6.3 step 4). Every line is in exactly one section; what
comes before the first heading has no title. A sheet of a workbook is a section of its own.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from tenderscout.documents.headings import FORMS, WITH_CLAUSES, Heading, Kind, heading
from tenderscout.documents.text import Page

# This many different titles on one page are a list of contents, not sections that start there,
# when each has a page number or is at most LISTING_GAP lines after the one before.
LISTING_TITLES = 3
LISTING_GAP = 6


@dataclass(frozen=True)
class Line:
    page: int
    text: str


@dataclass(frozen=True)
class Section:
    title: str | None
    lines: list[Line]

    @property
    def page(self) -> int:
        return self.lines[0].page


def find_sections(pages: Sequence[Page]) -> list[Section]:
    split = [(page, page.text.split("\n")) for page in pages]
    headings = [{} if page.title else _headings(lines) for page, lines in split]
    outline = _Outline(
        {
            h.title
            for found in headings
            for h in found.values()
            if h.kind is Kind.SECTION
        }
    )
    sections: list[Section] = []
    for (page, lines), found in zip(split, headings, strict=True):
        for index, text in enumerate(lines):
            if not text.strip():
                continue
            if page.title:
                title: str | None = page.title
            else:
                title = outline.title_after(found.get(index))
            new_sheet = page.title and sections and sections[-1].page != page.number
            if not sections or sections[-1].title != title or new_sheet:
                sections.append(Section(title, []))
            sections[-1].lines.append(Line(page.number, text))
    return sections


class _Outline:
    """Where we are in the document. `numbered` are the titles of its numbered sections."""

    def __init__(self, numbered: set[str]) -> None:
        self._numbered = numbered
        self._section: str | None = None  # the numbered section we are in
        self._title: str | None = None

    def title_after(self, found: Heading | None) -> str | None:
        """The title that holds from this line on."""
        if found is None:
            return self._title
        if found.kind is Kind.SECTION:
            # The same one again is the running header of the page: a sub-section goes on.
            if found.title != self._section:
                self._section = self._title = found.title
        elif found.kind is Kind.FORM:
            self._title = self._section or FORMS
        elif found.title == self._section:
            self._title = self._section
        elif not self._is_reference(found):
            self._title = found.title
        return self._title

    def _is_reference(self, found: Heading) -> bool:
        """It names a section that has its own numbered heading elsewhere, or is a clause."""
        if found.title in self._numbered:
            return True
        return found.kind is Kind.CLAUSE and self._section in WITH_CLAUSES


def _headings(lines: Sequence[str]) -> dict[int, Heading]:
    """The headings of one page by line, without those of a list of contents."""
    pairs = zip(lines, ["", *lines], strict=False)
    found = {
        i: h for i, (line, before) in enumerate(pairs) if (h := heading(line, before))
    }
    listed = {i for i, h in found.items() if h.entry}
    listed |= _if_listing(found, [i for i, h in found.items() if h.page_number])
    run: list[int] = []
    for index in found:
        if run and index - run[-1] > LISTING_GAP:
            listed |= _if_listing(found, run)
            run = []
        run.append(index)
    listed |= _if_listing(found, run)
    return {index: h for index, h in found.items() if index not in listed}


def _if_listing(found: Mapping[int, Heading], lines: Sequence[int]) -> set[int]:
    """These lines if they name too many sections to start them all, else none."""
    titles = {found[index].title for index in lines}
    return set(lines) if len(titles) >= LISTING_TITLES else set()
