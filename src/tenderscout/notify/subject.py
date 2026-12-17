"""Subject lines (§14.5). They hold the portal's words, so nothing in them may start a new header."""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence

from tenderscout.db.models import Tender
from tenderscout.eligibility import Estimate, notice_for
from tenderscout.eligibility.score_text import shown
from tenderscout.eligibility.verdict import ALL_LOTS
from tenderscout.facts import deadlines
from tenderscout.facts.deadlines import DATE_MISSING

PREFIX = "[TenderScout]"
MAX_TITLE = 80
NO_REFERENCE = "no reference"


def tender_subject(tender: Tender, verdict: str, estimates: Sequence[Estimate]) -> str:
    [closing] = deadlines([tender.pk])
    closes = f"Closes {closing.text}" if closing.at else f"Closes: {DATE_MISSING}"
    return " | ".join(
        [
            f"{PREFIX} {notice_for(verdict).label}",
            score_text(estimates),
            about(tender),
            closes,
        ]
    )


def about(tender: Tender) -> str:
    """The reference and the short title."""
    return (
        f"{one_line(tender.tender_ref or '') or NO_REFERENCE} | {short(tender.title)}"
    )


def score_text(estimates: Sequence[Estimate]) -> str:
    """84/100; the best one when the tender is in lots."""
    scored = [(one.score, one) for one in estimates if one.score is not None]
    if not scored:
        return "no score"
    score, best = max(scored, key=lambda pair: pair[0])
    lot = "" if best.lot == ALL_LOTS else f" (lot {one_line(best.lot)})"
    return f"{shown(score, best.pass_mark)}{lot}"


def short(title: str) -> str:
    """Cut at a word."""
    line = one_line(title)
    if len(line) <= MAX_TITLE:
        return line
    return f"{line[:MAX_TITLE].rsplit(' ', 1)[0][: MAX_TITLE - 1]}…"


def one_line(text: str) -> str:
    """Line breaks become spaces; other control and formatting characters go."""
    kept = (c for c in text if c.isspace() or unicodedata.category(c)[0] != "C")
    return " ".join("".join(kept).split())
