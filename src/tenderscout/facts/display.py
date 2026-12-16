"""Facts in words, for questions, the e-mail and the board."""

from __future__ import annotations

import datetime as dt
from typing import Any

from django.conf import settings
from django.utils import timezone

from tenderscout.facts.choice import Fact, moment, plain
from tenderscout.facts.observation import ALL_LOTS, State, is_date
from tenderscout.facts.sources import NAMES, SourceKind

_LABELS = {
    "closing_at": "closing date and time",
    "opening_at": "opening date and time",
    "published_at": "publication date",
    "pre_bid_meeting_at": "date of the pre-bid meeting",
    "site_visit_at": "date of the site visit",
    "method": "procurement method",
    "passmark": "pass mark",
    "marks_total": "total of the scoring table",
    "bid_validity_days": "bid validity in days",
    "bid_validity_until": "end of the bid validity",
    "tender_security_amount": "amount of the tender security",
}


def label(key: str) -> str:
    return _LABELS.get(key) or key.replace("_", " ")


def lot_prefix(lot: str) -> str:
    return "" if lot == ALL_LOTS else f"Lot {lot}: "


def value_text(fact: Fact) -> str:
    if fact.state == State.NOT_APPLICABLE:
        return "not applicable"
    value = plain(fact)
    if is_date(fact.key):
        at = timezone.localtime(moment(fact))
        time = f" {at:%H:%M}" if "T" in value else ""
        return f"{at.day} {at:%B %Y}{time}"
    if fact.key == "method":
        method = settings.TENDERSCOUT_CONFIG.methods.methods.get(value)
        return method.name if method else str(value)
    if fact.key.endswith("_amount") and isinstance(value, int | float):
        return f"KES {value:,}"
    return str(value)


def source_text(fact: Fact) -> str:
    """The source and place, such as: tender data sheet, p. 56."""
    name = NAMES[SourceKind(fact.source_kind)]
    return ", ".join([name, *place(next(iter(fact.sourcecitation_set.all()), None))])


def place(citation: Any) -> list[str]:
    """The page or sheet of a citation, as a list of at most one text."""
    if citation is None:
        return []
    if citation.page is not None:
        return [f"p. {citation.page}"]
    return [f"sheet {citation.sheet}"] if citation.sheet else []


def board_text(at: dt.datetime) -> str:
    """Kenyan time with the day of the week (§14.7): Thu 17 Dec 2026 11:00."""
    return f"{timezone.localtime(at):%a %d %b %Y %H:%M}"
