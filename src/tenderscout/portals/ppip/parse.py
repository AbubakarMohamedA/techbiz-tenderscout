"""Reading PPIP's `/api/active-tenders` answer (§4.1.1, §4.1.2).

The endpoint is internal and can change without notice (§4), so its shape is checked. A page that
cannot be read at all is a stop condition (§6.2.1); a single tender that cannot be read is left out
and named in `drift`, so the run goes on and the owner is told. Names, never values: what is
stored and sent holds no text of the page.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Any

from pydantic import ValidationError

from tenderscout.portals.base import PortalStop, StopReason
from tenderscout.portals.ppip.privacy import scrub
from tenderscout.portals.shapes import Model, local_time, place
from tenderscout.portals.types import DocumentLink, TenderStub

PORTAL = "PPIP"
ACTIVE_TENDERS = "/api/active-tenders"
LOCAL_FORMAT = "%Y-%m-%d %H:%M:%S"  # §4.1.2: local time in Nairobi, no zone

# PPIP's document type codes, as document.doc_type names them.
DOC_TYPES = {"tenderNotice": "NOTICE", "tenderDocument": "TENDER_DOCUMENT"}
ADDENDUM = "ADDENDUM"  # an addendum's files: in `addenda[].documents` (§8.4)


LocalTime = Annotated[datetime, local_time(LOCAL_FORMAT)]


class _Lookup(Model):
    id: int
    title: str


class _Entity(Model):
    id: int
    name: str


class _DocCategory(Model):
    code: str | None = None


class _DocType(Model):
    code: str | None = None
    description: str | None = None
    category: _DocCategory | None = None


class _Document(Model):
    id: int
    url: str
    description: str | None = None
    type: _DocType | None = None


class _Addendum(Model):
    id: int
    documents: list[_Document] | None = None


class _Tender(Model):
    id: int
    ocid: str
    title: str
    tender_ref: str | None = None
    description: str | None = None
    published_at: LocalTime
    close_at: LocalTime
    terminated: bool = False
    pe: _Entity
    procurement_category: _Lookup | None = None
    procurement_method: _Lookup | None = None
    documents: list[_Document]
    addenda: list[_Addendum] | None = None


class _Page(Model):
    current_page: int
    last_page: int
    per_page: int
    total: int
    data: list[dict[str, Any]]


@dataclass(frozen=True)
class ActivePage:
    number: int
    last: int
    stubs: tuple[TenderStub, ...]
    drift: tuple[
        str, ...
    ]  # where a tender could not be read: "data[3].close_at: missing"


def parse_active_page(body: object) -> ActivePage:
    """One page of active tenders. Raises PortalStop when the page's shape changed."""
    try:
        page = _Page.model_validate(body)
    except ValidationError as exc:
        raise _changed(place(exc)) from None
    stubs: list[TenderStub] = []
    drift: list[str] = []
    for index, record in enumerate(page.data):
        try:
            stubs.append(_stub(_Tender.model_validate(record), record))
        except ValidationError as exc:
            drift.append(place(exc, f"data[{index}]"))
    if drift and not stubs:
        raise _changed(drift[0])
    return ActivePage(page.current_page, page.last_page, tuple(stubs), tuple(drift))


def _stub(tender: _Tender, record: dict[str, Any]) -> TenderStub:
    category, method = tender.procurement_category, tender.procurement_method
    addenda = tender.addenda or []
    return TenderStub(
        portal=PORTAL,
        portal_key=tender.ocid,
        title=tender.title,
        tender_ref=tender.tender_ref,
        pe_name=tender.pe.name,
        pe_portal_id=tender.pe.id,
        category_id=category.id if category else None,
        category=category.title if category else None,
        method=method.title if method else None,
        published_at=tender.published_at,
        close_at=tender.close_at,
        terminated=tender.terminated,
        documents=tuple(_link(d) for d in tender.documents),
        raw=scrub(record),
        description=tender.description,
        addenda=tuple(str(a.id) for a in addenda),
        addendum_documents=tuple(
            _link(d, ADDENDUM) for a in addenda for d in a.documents or []
        ),
    )


def _link(document: _Document, doc_type: str | None = None) -> DocumentLink:
    code = document.type.code if document.type else None
    return DocumentLink(
        portal_doc_id=str(document.id),
        url=document.url,
        title=document.description,
        doc_type=doc_type or DOC_TYPES.get(code or "", "OTHER"),
    )


def _changed(where: str) -> PortalStop:
    return PortalStop(StopReason.RESPONSE_SHAPE, f"{ACTIVE_TENDERS}: {where}")
