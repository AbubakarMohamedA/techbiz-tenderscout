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
_CONTENTS_ENTRY = re.compile(r"(?:[.…·_]\s?){4,}\s*\d+\s*$")


def match_quote(text: str, snippet: str) -> Match:
    page, words = _normal(text), _normal(snippet)
    if not words:
        return "NOT_FOUND"
    # Not as a piece of a longer number: 7 in 17, 5000 in 5000000.
    if re.search(rf"(?<!\d){re.escape(words)}(?!\d)", page):
        return "EXACT"
    return "NEAR" if _is_near(page.split(), words) else "NOT_FOUND"


def find_quote(
    document_id: int, snippet: str, *, page: int | None, sheet: str | None
) -> Match:
    """Looks in the stored chunks that touch this page, or that belong to this sheet. The document
    must have been processed (FR-019): without chunks nothing is found."""
    chunks = DocChunk.objects.filter(document_id=document_id)
    if page is not None:
        chunks = chunks.filter(page_from__lte=page, page_to__gte=page)
    elif sheet is not None:
        chunks = chunks.filter(section=sheet)
    texts = chunks.order_by("id").values_list("text", flat=True)
    return match_quote("\n".join(text or "" for text in texts), snippet)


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


def _is_near(page: list[str], snippet: str) -> bool:
    """Compares every run of words as long as the snippet, or one word shorter or longer."""
    count, digits = len(snippet.split()), _DIGITS.findall(snippet)
    matcher = SequenceMatcher(None, autojunk=False)
    matcher.set_seq2(snippet)
    for size in {max(count - 1, 1), count, count + 1}:
        for start in range(len(page) - size + 1):
            window = " ".join(page[start : start + size])
            if _DIGITS.findall(window) != digits:
                continue
            matcher.set_seq1(window)
            if (
                matcher.real_quick_ratio() >= NEAR_RATIO
                and matcher.quick_ratio() >= NEAR_RATIO
                and matcher.ratio() >= NEAR_RATIO
            ):
                return True
    return False
