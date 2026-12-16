"""What a portal adapter gives (§6.2): tenders as listed, and the tender once recorded."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class DocumentLink:
    """A file the portal lists for a tender. `doc_type` uses document.doc_type's names."""

    portal_doc_id: str
    url: str
    title: str | None
    doc_type: str


@dataclass(frozen=True)
class TenderStub:
    """A tender as the portal's list shows it. Times are aware, in Africa/Nairobi."""

    portal: str
    portal_key: str  # PPIP ocid, e-GP numeric Tender ID
    title: str
    tender_ref: str | None
    pe_name: str
    pe_portal_id: int | None
    category_id: int | None
    category: str | None
    method: str | None
    published_at: datetime | None  # e-GP: on the notice page only
    close_at: datetime | None
    terminated: bool
    documents: tuple[DocumentLink, ...]
    raw: Mapping[str, Any] = field(repr=False, compare=False)  # without personal data
    opens_at: datetime | None = None  # submission start, where the list shows it (e-GP)
    description: str | None = None  # what is bought: PPIP's list, e-GP's notice
    registration_call: bool = False  # found by the category gate (§9.5)
    addenda: tuple[str, ...] = ()  # the portal's ids of its addenda (PPIP's list)
    addendum_documents: tuple[DocumentLink, ...] = ()  # the files of those addenda
    url: str | None = None  # its own page, as the portal made the address (e-GP)

    @property
    def files(self) -> tuple[DocumentLink, ...]:
        """Everything to download: the tender's documents, then its addenda's."""
        return self.documents + self.addendum_documents


@dataclass(frozen=True)
class TenderDetail:
    """A tender recorded in the database: `tender_id` is its `tender` row."""

    stub: TenderStub
    tender_id: int
    created: bool
