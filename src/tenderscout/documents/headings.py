"""Recognises the headings of Kenyan standard tender documents (§6.3 step 4, §10.1).

A heading is a line of its own: numbered ("SECTION III - EVALUATION AND QUALIFICATION CRITERIA") or
one of the known titles in capitals ("PRICE SCHEDULE"). The same words inside a sentence, or a
reference such as "Section III, Evaluation and Qualification Criteria", are not headings.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from enum import Enum

MAX_CHARS = 160
FORMS = "Forms"
# Their numbered clauses have titles such as "10. TECHNICAL SPECIFICATIONS".
WITH_CLAUSES = (
    "Instructions to Tenderers",
    "General Conditions of Contract",
    "Special Conditions of Contract",
)

# Title the bot stores → words the heading starts with. The first match wins.
_KNOWN: tuple[tuple[str, str], ...] = (
    (
        "Invitation to Tender",
        r"(letter of )?invitations? (to|for) (tender|bid|proposal|quotation|"
        r"expressions? of interest)s?|tender notice",
    ),
    (
        "Instructions to Tenderers",
        r"instructions? to (tenderers|proposers|bidders|consultants|candidates)",
    ),
    ("Tender Data Sheet", r"((tender|tendering|proposal|bid) )?data ?sheet"),
    (
        "Evaluation and Qualification Criteria",
        r"evaluation and qualification( criteria)?|(evaluation|qualification) criteria|"
        r"(mandatory|preliminary) (evaluation )?(requirements|criteria)|"
        r"(preliminary|technical|financial) evaluation( criteria)?",
    ),
    ("Terms of Reference", r"terms of reference"),
    ("Technical Specifications", r"technical (specifications?|requirements)"),
    (
        "Price Schedule",
        r"price schedules?|schedules? of prices|bills? of quantities",
    ),
    (
        "Schedule of Requirements",
        r"schedules? of requirements|requirements (of|description)|"
        r"(procuring entity|purchaser|employer).?s.? requirements",
    ),
    ("General Conditions of Contract", r"general conditions( of contract)?"),
    ("Special Conditions of Contract", r"special conditions( of contract)?"),
    ("Contract Forms", r"contract forms"),
    (FORMS, r"(tendering|tender|proposal|bidding|standard) forms|tendering$"),
)
_KNOWN_RE = [(title, re.compile(rf"({p})(?!\w)", re.IGNORECASE)) for title, p in _KNOWN]
_NUMBERED = re.compile(
    r"(?P<word>section|part)\s+(?P<number>[ivxl]+|\d{1,2})\s*(?P<letter>\([a-z]\))?"
    r"(?P<mark>[\s.:–—-]+)(?P<title>\S.*)",
    re.IGNORECASE,
)
_ITEM_NUMBER = re.compile(
    r"^(\d{1,2}(\.\d{1,2})*[.)]?|[A-Z][.)]|\(?[ivx]{1,5}\))\s+(?=\S)", re.IGNORECASE
)
# Dots or a wide gap, then the page number: a contents entry or a running header.
_PAGE_NUMBER = re.compile(r"(\s*[.…·_]{2,}[\s.…·_]*|\s*…\s*|\s{2,})\d*\s*$")
# The line before a heading is complete; after one of these its sentence goes on.
_GOES_ON = re.compile(
    r"([,/(]|\b(the|an?|and|or|of|in|to|with|by|for|from|on|as|per|under|this|any|its|their"
    r"|no|not|is|are|be|see))\s*$",
    re.IGNORECASE,
)
_SENTENCE = re.compile(r",\s+[a-z]|[,;]$|[a-z]\.$")
_AFTER_TITLE = re.compile(r"\s*(\([A-Z]{2,5}\)\s*)?($|[:–—-]|(FOR|OF|AND|TO)\b)")
_FORM = re.compile(r"(FORM\b|[A-Z' -]+ FORM$)")
_SMALL_WORDS = {"And", "Of", "The", "To", "For", "In", "On"}


class Kind(Enum):
    SECTION = 1  # "SECTION II - TENDER DATA SHEET", also with "PART"
    TITLE = 2  # "PRICE SCHEDULE"
    CLAUSE = 3  # "10. TECHNICAL SPECIFICATIONS": a title with an item number
    FORM = 4  # "FORM OF TENDER": one form, which belongs to a section of forms


@dataclass(frozen=True)
class Heading:
    title: str
    kind: Kind
    page_number: bool = False  # followed by one: a contents entry or a running header
    entry: bool = False  # "ii) Section II - ...": only lists of contents have these


def heading(line: str, before: str = "") -> Heading | None:
    """The heading in `line`, if it is one. `before` is the line above it on the page."""
    if len(line) > MAX_CHARS or _GOES_ON.search(before):
        return None
    text = _PAGE_NUMBER.sub("", line).strip()
    words = _ITEM_NUMBER.sub("", text)
    if match := _NUMBERED.fullmatch(words):
        found = _numbered(match)
        if found and words != text:
            found = replace(found, entry=True)
    else:
        found = _capitals(words, Kind.TITLE if words == text else Kind.CLAUSE)
    if found and text != line.strip():
        return replace(found, page_number=True)
    return found


def _known(text: str) -> tuple[str, str] | None:
    """The stored title, and what follows the known words."""
    for title, pattern in _KNOWN_RE:
        if match := pattern.match(text):
            return title, text[match.end() :]
    return None


def _numbered(match: re.Match[str]) -> Heading | None:
    words = match["title"].strip()
    if _SENTENCE.search(words):
        return None
    marked = bool(match["mark"].strip())
    known = _known(words)
    if known and (marked or _AFTER_TITLE.match(known[1])):
        return Heading(known[0], Kind.SECTION)
    if match["word"].lower() == "part" or not marked or not words[0].isupper():
        return None  # "PART 3 - CONTRACT" only groups sections; "Section 25 of the Act"
    number = f"{match['number'].upper()}{(match['letter'] or '').upper()}"
    return Heading(f"Section {number} - {_title_case(words)}", Kind.SECTION)


def _capitals(text: str, kind: Kind) -> Heading | None:
    if not text.isupper():
        return None
    known = _known(text)
    if known and _AFTER_TITLE.match(known[1]):
        return Heading(known[0], kind)
    if _FORM.match(text):
        return Heading(FORMS, Kind.FORM)
    return None


def _title_case(text: str) -> str:
    if not text.isupper():
        return text
    first, *rest = (word.capitalize() for word in text.split())
    return " ".join([first, *(w.lower() if w in _SMALL_WORDS else w for w in rest)])
