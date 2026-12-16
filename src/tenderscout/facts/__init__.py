"""Key facts of a tender with their sources, conflicts and questions (§7.1, FR-072, ADR 0016).

Whoever reads a portal or a document calls `save_facts` with what it saw. Every value is kept with its
source and citation; one is chosen by the blueprint's order or by a person (`confirm`). Boards,
reminders and alerts take dates from `deadlines` and `alert_dates`, never from
`tender.closing_at`: when sources disagree the earliest counts until a person confirms.
"""

from __future__ import annotations

from tenderscout.facts.deadlines import Deadline, alert_dates, deadlines
from tenderscout.facts.email import email_section
from tenderscout.facts.observation import Observation, Quote, State, state_of
from tenderscout.facts.sources import SourceKind, precedence, source_kind
from tenderscout.facts.store import confirm, save_facts

__all__ = [
    "Deadline",
    "Observation",
    "Quote",
    "SourceKind",
    "State",
    "alert_dates",
    "confirm",
    "deadlines",
    "email_section",
    "precedence",
    "save_facts",
    "source_kind",
    "state_of",
]
