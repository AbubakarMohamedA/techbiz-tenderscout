"""Procurement method identification and labels (blueprint §9.7.1–9.7.2, FR-021, ADR 0024).

`label_tender(tender_id)` reads the portal's method field (`tender.method`) and the processed
documents, stores the label in `tender.method_code` and records the decision. `identify()` does the
same without the database. The documents win over the field, and `MethodDecision.note` says so.
"""

from __future__ import annotations

from tenderscout.methods.cues import Cue, Passage
from tenderscout.methods.identify import MethodDecision, identify
from tenderscout.methods.store import label_tender

__all__ = ["Cue", "MethodDecision", "Passage", "identify", "label_tender"]
