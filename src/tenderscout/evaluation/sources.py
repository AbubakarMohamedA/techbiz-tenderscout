"""Finds quoted words in the converted source texts, which stay outside Git (ADR 0009).

Layout: `<root>/<TID>/text/<file>`, with `=== PAGE n ===` lines in texts made from PDFs. Words
match exactly after removing case, spacing and punctuation; a nearly equal snippet does not
count, because one changed digit would still be 97% equal.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol

from tenderscout.evaluation.model import Fixture

type MatchState = Literal["EXACT", "ADJACENT", "NOT_FOUND"]

CONTACT = "[contact removed]"
HASHES = "sources.json"
NOT_CHECKED = "CITATIONS NOT CHECKED"

_PAGE = re.compile(r"^=== PAGE (\d+)(?: \(OCR\))? ===$", re.MULTILINE)
_CONTACTS = re.compile(
    r"[\w.+-]+\s?@\s?[\w-]+(?:\.[\w-]+)+"  # e-mail, also split by a space
    r"|\+\s?254[\d ]{8,}(?:/\d+)*"
    r"|\b0\d{2,3}[ -]?\d{6,7}(?:/\d{3,})*\b"
    r"|\b(?:Mr|MR|Mrs|MRS|Ms|MS|Dr|DR|Prof|PROF)\.\s+[A-Z][\w'-]+\s+[A-Z][\w'-]+"
)


class SourcesMissing(Exception):
    """The folder with the source texts is not there, so citations cannot be checked."""


class SourceLookup(Protocol):
    def find(
        self, tid: str, file: str, page: int | None, snippet: str
    ) -> MatchState: ...


def redact(text: str) -> str:
    """Replace e-mail addresses, telephone numbers and titled personal names."""
    return _CONTACTS.sub(CONTACT, text)


def _normal(text: str) -> str:
    """The form that is compared. Contacts go from both sides: fixtures do not hold them."""
    return re.sub(r"[\W_]+", " ", redact(text).lower()).strip()


def _contains(text: str, words: str) -> bool:
    """`words` is in `text`, and not as a piece of a longer number (50 in 500)."""
    return bool(words) and bool(
        re.search(rf"(?<!\d){re.escape(words)}(?!\d| \d{{3}}\b)", text)
        if words[-1].isdigit()
        else re.search(rf"(?<!\d){re.escape(words)}", text)
    )


class SourceFolder:
    def __init__(self, root: Path) -> None:
        hint = "point GOLDEN_SOURCE_DIR at the folder with <TID>/text/ (README §3)"
        if not root.is_dir():
            raise SourcesMissing(f"source folder {root} does not exist; {hint}")
        if not any(root.glob("T[0-9][0-9]/text")):
            raise SourcesMissing(f"source folder {root} holds no tender; {hint}")
        self._root = root
        self._pages: dict[Path, dict[int | None, str]] = {}

    def path(self, tid: str, file: str) -> Path | None:
        """The text file, or None. A name is never allowed to lead out of the folder."""
        if not re.fullmatch(r"T\d\d", tid) or Path(file).name != file:
            return None
        path = self._root / tid / "text" / file
        return path if path.is_file() else None

    def find(self, tid: str, file: str, page: int | None, snippet: str) -> MatchState:
        path = self.path(tid, file)
        if path is None:
            return "NOT_FOUND"
        pages = self._read(path)
        words = _normal(snippet)
        if _contains(pages.get(page, ""), words):
            return "EXACT"
        if page in pages and page is not None:
            # A passage can run over a page break.
            if any(_contains(pages.get(p, ""), words) for p in (page - 1, page + 1)):
                return "ADJACENT"
        return "NOT_FOUND"

    def page_text(self, tid: str, file: str, page: int | None) -> str:
        path = self.path(tid, file)
        return self._read(path).get(page, "") if path else ""

    def _read(self, path: Path) -> dict[int | None, str]:
        """Normalised text by page; None holds the whole file (spreadsheets)."""
        if path not in self._pages:
            parts = _PAGE.split(path.read_text(encoding="utf-8"))
            pages: dict[int | None, str] = {None: _normal(" ".join(parts[::2]))}
            for number, text in zip(parts[1::2], parts[2::2], strict=True):
                pages[int(number)] = _normal(text)
            self._pages[path] = pages
        return self._pages[path]


@dataclass(frozen=True)
class CitationCheck:
    total: int
    problems: list[str]


def citations(node: Any, where: str = "$") -> Iterator[tuple[str, dict[str, Any]]]:
    """Every `{file, page, snippet}` object in an analysis, with its place in the JSON."""
    if isinstance(node, dict):
        if {"file", "page", "snippet"} <= node.keys():
            yield where, node
        for key, value in node.items():
            yield from citations(value, f"{where}.{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from citations(value, f"{where}[{index}]")


def check_citations(
    fixture: Fixture, sources: SourceFolder, golden: Path
) -> CitationCheck:
    """Every citation is in the source text, and the text is the one that was analysed."""
    hashes = json.loads((golden / HASHES).read_text(encoding="utf-8"))
    problems: list[str] = []
    for name, expected in hashes.get(fixture.tid, {}).items():
        path = sources.path(fixture.tid, name)
        if path is None:
            problems.append(f"{fixture.tid}: source text {name} is missing")
        elif sha256(path) != expected:
            problems.append(f"{fixture.tid}: source text {name} has changed")
    total = 0
    for where, cite in citations(fixture.document):
        total += 1
        state = sources.find(
            fixture.tid, cite["file"], cite["page"], str(cite["snippet"])
        )
        if state == "NOT_FOUND":
            problems.append(
                f"{fixture.tid}: {where}: snippet not found in {cite['file']}"
                f" page {cite['page']}"
            )
    return CitationCheck(total, problems)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
