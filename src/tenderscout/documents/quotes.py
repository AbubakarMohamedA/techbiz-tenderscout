"""Checks that a quoted passage is in the document, on the page given (§10.2, §13.5).

Case, spacing, punctuation and joined letters (ﬁ) do not matter. A nearly equal passage counts as
NEAR, but never with other digits: one changed digit in a date would still be 97% equal.
"""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from typing import Literal

from tenderscout.db.models import DocChunk

type Match = Literal["EXACT", "NEAR", "NOT_FOUND"]

NEAR_RATIO = 0.9
_THOUSANDS = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")
_NOT_WORDS = re.compile(r"[\W_]+")
_DIGITS = re.compile(r"\d+")
# One word of `_normal`, read on the original text: a number keeps its thousands commas.
_WORD = re.compile(r"\d+(?:,\d{3})+(?!\d)|[^\W_]+")
_CONTENTS_ENTRY = re.compile(r"(?:[.…·_]\s?){4,}\s*\d+\s*$")


def match_quote(text: str, snippet: str) -> Match:
    page, words = _normal(text), _normal(snippet)
    if not words:
        return "NOT_FOUND"
    # Not as a piece of a longer number: 7 in 17, 5000 in 5000000.
    if re.search(rf"(?<!\d){re.escape(words)}(?!\d)", page):
        return "EXACT"
    return "NEAR" if _near_window(page.split(), words) else "NOT_FOUND"


def document_words(document_id: int, snippet: str, *, page: int) -> str | None:
    """The page's own words for a snippet found there (EXACT or NEAR), as they stand in the text,
    with their case, punctuation and joined letters; only spacing is made single. None when
    nothing on the page is near enough, or when a character makes the words hard to count."""
    plain = "\n".join(t or "" for t in _page_chunks(document_id, page))
    words = [(m.start(), m.end()) for m in _WORD.finditer(plain)]
    tokens = [_normal(plain[a:b]) for a, b in words]
    if tokens != _normal(plain).split():  # the two readings must agree word for word
        return None
    window = _near_window(tokens, _normal(snippet), best=True)
    if window is None:
        return None
    start, size = window
    return " ".join(plain[words[start][0] : words[start + size - 1][1]].split())


def find_quote(
    document_id: int, snippet: str, *, page: int | None, sheet: str | None
) -> Match:
    """Looks in the stored chunks that touch this page, or that belong to this sheet. The document
    must have been processed (FR-019): without chunks nothing is found."""
    if page is not None:
        texts = _page_chunks(document_id, page)
    else:
        chunks = DocChunk.objects.filter(document_id=document_id)
        if sheet is not None:
            chunks = chunks.filter(section=sheet)
        texts = list(chunks.order_by("id").values_list("text", flat=True))
    return match_quote("\n".join(text or "" for text in texts), snippet)


def _page_chunks(document_id: int, page: int) -> list[str | None]:
    chunks = DocChunk.objects.filter(
        document_id=document_id, page_from__lte=page, page_to__gte=page
    )
    return list(chunks.order_by("id").values_list("text", flat=True))


def is_contents_entry(document_id: int, snippet: str, page: int) -> bool:
    """The words are on that page only in a list of contents: dots and a page number follow."""
    chunks = DocChunk.objects.filter(
        document_id=document_id, page_from__lte=page, page_to__gte=page
    )
    lines = [
        line
        for text in chunks.values_list("text", flat=True)
        for line in (text or "").split("\n")
        if match_quote(line, snippet) == "EXACT"
    ]
    return bool(lines) and all(_CONTENTS_ENTRY.search(line) for line in lines)


def _normal(text: str) -> str:
    plain = _THOUSANDS.sub("", unicodedata.normalize("NFKC", text))
    return _NOT_WORDS.sub(" ", plain).casefold().strip()


def _near_window(
    page: list[str], snippet: str, *, best: bool = False
) -> tuple[int, int] | None:
    """(first word, number of words) of a run of words as long as the snippet, or one word
    shorter or longer, that is nearly equal to it: the first one found, or with `best` the most
    nearly equal (the first of those)."""
    count, digits = len(snippet.split()), _DIGITS.findall(snippet)
    matcher = SequenceMatcher(None, autojunk=False)
    matcher.set_seq2(snippet)
    found: tuple[float, int, int] | None = None
    for size in sorted({max(count - 1, 1), count, count + 1}):
        for start in range(len(page) - size + 1):
            window = " ".join(page[start : start + size])
            if _DIGITS.findall(window) != digits:
                continue
            matcher.set_seq1(window)
            if (
                matcher.real_quick_ratio() >= NEAR_RATIO
                and matcher.quick_ratio() >= NEAR_RATIO
                and (ratio := matcher.ratio()) >= NEAR_RATIO
            ):
                if not best:
                    return start, size
                if found is None or ratio > found[0]:
                    found = (ratio, start, size)
    return None if found is None else found[1:]
