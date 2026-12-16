"""Which listed tenders are recorded and get their documents. The category gate (FR-013) and the
classifier (FR-017) plug in here, for both portals."""

from __future__ import annotations

from collections.abc import Callable

from tenderscout.portals.types import TenderStub

Wanted = Callable[[TenderStub], bool]


def nothing_yet(_stub: TenderStub) -> bool:
    """Until the category gate (FR-013) and the classifier (FR-017) exist, no tender is
    recorded and no document fetched: the night run reads the list only (ADR 0031)."""
    return False
