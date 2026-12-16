"""Words in a notice or tender document that name its procurement method (§9.7.2 step 2).

Three tiers, strongest first:

- SAYS_MORE: the wording §9.7.2 lists, which says more than the portal's field ("two-stage",
  "shortlisted firms", "notice of intention to use single-source", "framework agreement", ...).
- NAMED: the method's own name ("Request for Quotation"), or the e-GP cover's "Procurement Method:"
  line.
- GENERIC: open-tender wording. PPRA's invitation template says "open competitive method" even in
  RFQ documents, so this tier never overrides the portal field.

Only the places where a notice states its method are read: addenda, the portal notice, the e-GP
cover, the tender data sheet and the invitation on any page, and other tender-document parts on their
first pages. Standard template text is never read.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import IntEnum

from django.conf import settings

from tenderscout.facts import SourceKind

FIRST_PAGES = 3
_ANY_PAGE = {
    SourceKind.ADDENDUM,
    SourceKind.PORTAL_NOTICE,
    SourceKind.EGP_COVER,
    SourceKind.TDS,
    SourceKind.INVITATION,
}
_QUOTE_MAX = 300


class Tier(IntEnum):
    SAYS_MORE = 1
    NAMED = 2
    GENERIC = 3


@dataclass(frozen=True)
class Passage:
    """Text of a tender's document, with where it is."""

    text: str
    source: SourceKind
    page: int | None = None
    document_id: int | None = None


@dataclass(frozen=True)
class Cue:
    code: str
    tier: Tier
    order: int  # of the rule within the tier list: more specific first
    quote: str  # the sentence with the words, as the document has it
    source: SourceKind
    page: int | None
    document_id: int | None


def _rule(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


# (code, tier, pattern). Within a tier, the more specific rule comes first: an RFP for shortlisted
# firms also mentions their expressions of interest.
_RULES: tuple[tuple[str, Tier, re.Pattern[str]], ...] = (
    (
        "SINGLE_SOURCE_INTENT",
        Tier.SAYS_MORE,
        _rule(
            r"\bintention\s+to\s+(?:use|procure|apply|award)\b[^.]{0,40}?\bsingle[\s-]*sourc"
            r"|\bsingle[\s-]*source\s+selection\b"
        ),
    ),
    (
        "TWO_STAGE",
        Tier.SAYS_MORE,
        _rule(r"\btwo[\s-]*stage\s+(?:tender(?:ing)?|procurement|bidding|method)\b"),
    ),
    (
        "RFP",
        Tier.SAYS_MORE,
        _rule(
            r"\bshort[\s-]*listed\s+(?:firms|consultants|tenderers|bidders|candidates)\b"
        ),
    ),
    (
        "REGISTRATION",
        Tier.SAYS_MORE,
        _rule(
            r"\b(?:pre[\s-]*qualification|registration)\s+of\s+"
            r"(?:suppliers|contractors|consultants|firms|vendors|service\s+providers)\b"
        ),
    ),
    (
        "RESTRICTED",
        Tier.SAYS_MORE,
        _rule(
            r"\brestricted\s+(?:tender(?:ing)?|to\s+(?:the\s+)?pre[\s-]*qualified)\b"
            r"|\bpre[\s-]*qualified\s+(?:firms|tenderers|bidders|suppliers)\s+only\b"
        ),
    ),
    ("EOI", Tier.SAYS_MORE, _rule(r"\bexpressions?\s+of\s+interest\b")),
    (
        "FRAMEWORK",
        Tier.SAYS_MORE,
        _rule(r"\bframework\s+(?:agreement|contract)s?\b|\bmini[\s-]*competition\b"),
    ),
    (
        "E_AUCTION",
        Tier.SAYS_MORE,
        _rule(r"\b(?:electronic|e)[\s-]*(?:reverse\s+)?auction\b"),
    ),
    ("DESIGN", Tier.SAYS_MORE, _rule(r"\bdesign\s+(?:competition|contest)\b")),
    (
        "NEGOTIATION",
        Tier.SAYS_MORE,
        _rule(r"\bcompetitive\s+negotiations?\b|\bbest\s+and\s+final\s+offer\b"),
    ),
    ("RFQ", Tier.NAMED, _rule(r"\brequest\s+for\s+quotations?\b")),
    ("RFP", Tier.NAMED, _rule(r"\brequest\s+for\s+proposals?\b")),
    ("DIRECT", Tier.NAMED, _rule(r"\bdirect\s+procurement\b")),
    (
        "OTHER",
        Tier.NAMED,
        _rule(
            r"\bspecially\s+permitted\s+(?:procurement|method)\b"
            r"|\blow[\s-]*value\s+procurement\b|\bforce\s+account\b"
        ),
    ),
    (
        "OPEN",
        Tier.GENERIC,
        _rule(r"\bopen\s+(?:national\s+|international\s+)?tender(?:ing)?\b"),
    ),
)
# The e-GP cover: "Procurement Method:", then the portal's value on the next line.
_LABELLED = re.compile(
    r"\bprocurement\s+method\s*:\s*(?P<value>[^\n:]+)", re.IGNORECASE
)


def is_read(passage: Passage) -> bool:
    """Whether the passage is a place where a notice states its method."""
    if passage.source in _ANY_PAGE:
        return True
    return (
        passage.source is SourceKind.TENDER_DOCUMENT
        and (passage.page or 1) <= FIRST_PAGES
    )


def find_cues(passage: Passage) -> list[Cue]:
    """Every method the passage names, once per rule."""
    if not is_read(passage):
        return []
    found = []
    for order, (code, tier, pattern) in enumerate(_RULES):
        match = pattern.search(passage.text)
        if match:
            found.append(_cue(passage, code, tier, order, match))
    labelled = _LABELLED.search(passage.text)
    if labelled:
        named = settings.TENDERSCOUT_CONFIG.methods.code_for(labelled["value"])
        if named is not None:
            found.append(_cue(passage, named, Tier.NAMED, -1, labelled))
    return found


def _cue(
    passage: Passage, code: str, tier: Tier, order: int, match: re.Match[str]
) -> Cue:
    return Cue(
        code,
        tier,
        order,
        _sentence(passage.text, match),
        passage.source,
        passage.page,
        passage.document_id,
    )


def _sentence(text: str, match: re.Match[str]) -> str:
    """The sentence (or line) around the match, at most `_QUOTE_MAX` characters."""
    start = (
        max(text.rfind(end, 0, match.start()) for end in (". ", "\n", "! ", "? ")) + 1
    )
    ends = [i for i in (text.find(e, match.end()) for e in (". ", "\n")) if i >= 0]
    end = min(ends) + 1 if ends else len(text)
    quote = " ".join(text[start:end].split())
    if match.end() - start > _QUOTE_MAX:  # a long line: keep the words themselves
        quote = " ".join(match.group(0).split())
    return quote[:_QUOTE_MAX]
