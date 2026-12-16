"""Which recorded tenders get their documents. The classifier (FR-017) plugs in here, for both
portals, after the category gate (tenderscout.portals.gate)."""

from __future__ import annotations

from collections.abc import Callable

from tenderscout.portals.types import TenderStub

Wanted = Callable[[TenderStub], bool]


def nothing_yet(_stub: TenderStub) -> bool:
    """Until the classifier (FR-017) exists, no document is fetched: the night run records
    what the category gate keeps (ADR 0034)."""
    return False
