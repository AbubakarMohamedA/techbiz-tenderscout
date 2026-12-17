"""Tenders with files, recorded as the portal adapters record them; the bytes are made up."""

from __future__ import annotations

import io
import zipfile
from typing import Any

from common.storage import ObjectStore
from tenderscout.db.models import Document, Tender, TenderBundle, TenderSource
from tenderscout.packs import Bundle
from tenderscout.portals.downloads import Fetched, PortalFile, keep, keep_page
from tenderscout.portals.ppip.parse import parse_active_page
from tenderscout.portals.records import store_tender
from tests.db.factories import make_tender
from tests.portals import ppip_data

REF = "ORPP_OT_02_2026-2027"  # ORPP/OT/02/2026-2027 as a file-name part
NOTICE_NAME = "1796283208087-tender-notice.pdf"
RFP_NAME = ppip_data.IPPMS_DOCS["1631198"].rsplit("/", 1)[1]
ADDENDUM: dict[str, Any] = {
    "id": 900,
    "title": "Clarifications",
    "documents": [
        {"id": 77, "url": "/storage/Documents/9-clarifications.pdf", "description": "C"}
    ],
}


def ppip_tender(**changes: Any) -> Tender:
    """The recorded IPPMS tender, as tonight's list gives it."""
    record = ppip_data.tender() | changes
    stub = parse_active_page(ppip_data.page_of([record])).stubs[0]
    tender_id, _ = store_tender(stub)
    return Tender.objects.get(pk=tender_id)


def ppip_file(  # noqa: PLR0913, PLR0917  (a file has that many properties)
    store: ObjectStore,
    tender: Tender,
    doc_id: str,
    data: bytes,
    name: str,
    doc_type: str = "TENDER_DOCUMENT",
) -> Document:
    file = PortalFile(tender.pk, doc_id, f"title of {doc_id}", doc_type)
    url = f"https://tenders.go.ke/storage/Documents/{name}"
    return keep(store, "PPIP", file, Fetched(data, name, url))


def ippms(store: ObjectStore, **changes: Any) -> Tender:
    """Both of its files, fetched in the other order than the portal lists them."""
    tender = ppip_tender(**changes)
    ppip_file(store, tender, "1631198", b"%PDF the RFP", RFP_NAME)
    ppip_file(store, tender, "1631168", b"%PDF the notice", NOTICE_NAME, "NOTICE")
    return tender


def egp_tender(**values: Any) -> Tender:
    tender: Tender = make_tender(**({"tender_ref": "KEN/1"} | values))
    TenderSource.objects.create(
        tender=tender,
        portal="EGP",
        portal_key="40448",
        portal_url="https://egpkenya.go.ke/#/notice/40448",
        raw_json={"list": {"tenderdetailid": 40448}, "notice": {"sourceOfFund": "GoK"}},
    )
    return tender


def egp_file(
    store: ObjectStore, tender: Tender, slot: str, data: bytes, name: str
) -> Document:
    """`slot` is `document:v1` or `attachment-1:v1`: what the file is, and the notice's version."""
    file = PortalFile(tender.pk, f"40448:{slot}", "Tender document", "TENDER_DOCUMENT")
    return keep(store, "EGP", file, Fetched(data, name, "https://egpkenya.go.ke/#/t"))


def egp_notice(store: ObjectStore, tender: Tender, data: bytes) -> Document:
    file = PortalFile(tender.pk, "40448:notice:v1", "Tender notice", "NOTICE")
    return keep_page(store, "EGP", file, data, "https://egpkenya.go.ke/#/notice/40448")


def zipped(files: dict[str, bytes]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return out.getvalue()


def unzipped(store: ObjectStore, key: str | None) -> dict[str, bytes]:
    """Name to bytes, in the archive's order."""
    assert key is not None
    with zipfile.ZipFile(io.BytesIO(store.get(key))) as archive:
        assert archive.testzip() is None
        return {name: archive.read(name) for name in archive.namelist()}


def portal_zip(store: ObjectStore, bundle: Bundle) -> dict[str, bytes]:
    return unzipped(store, bundle.row.portal_docs_zip_key)


def full_zip(store: ObjectStore, bundle: Bundle) -> dict[str, bytes]:
    """Without the top folder, whose name is checked."""
    files = unzipped(store, bundle.row.bundle_zip_key)
    tops = {name.split("/", 1)[0] for name in files}
    assert len(tops) == 1
    assert tops.pop().endswith("_TenderBundle")
    return {name.split("/", 1)[1]: data for name, data in files.items()}


def stored_row(tender: Tender) -> TenderBundle:
    return TenderBundle.objects.get(tender=tender)
