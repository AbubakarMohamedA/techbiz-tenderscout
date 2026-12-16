"""Work type and "nothing to build" triage (blueprint §9.3.1, §9.7.1, §11.2; FR-074, ADR 0025).

`triage_tender(tender_id)` labels what the tender really asks for (`tender.work_type`), sets
`nothing_to_build`, stores the supplier a direct procurement names and the AGPO reservation the
mandatory documents imply. Licence, support, hardware/service and direct tenders go to the short
`digest()` with their reason and get no draft (`in_main_queue`); they stay searchable. `triage()`
does the same without the database.
"""

from __future__ import annotations

from tenderscout.triage.decide import Triage, TriageInput, triage
from tenderscout.triage.method_note import Note, Priority, Reading
from tenderscout.triage.reserved import RequirementLine, Reservation
from tenderscout.triage.store import DigestLine, digest, in_main_queue, triage_tender
from tenderscout.triage.worktype import (
    NOTHING_TO_BUILD,
    System,
    WorkType,
    WorkTypeDecision,
    decide_work_type,
)

__all__ = [
    "NOTHING_TO_BUILD",
    "DigestLine",
    "Note",
    "Priority",
    "Reading",
    "RequirementLine",
    "Reservation",
    "System",
    "Triage",
    "TriageInput",
    "WorkType",
    "WorkTypeDecision",
    "decide_work_type",
    "digest",
    "in_main_queue",
    "triage",
    "triage_tender",
]
