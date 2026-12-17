"""Which files the portals show for a tender now, in their order and with their own names (§13.6).

A `document` row is one content, so it cannot say this alone: equal bytes under two names are one
row, and the row has no file name. The audit row of each download has both (ADR 0029).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import unquote, urlsplit

from tenderscout import audit
from tenderscout.db.models import AuditLog, Document, Tender, TenderSource

PAGES = (
    "notices/"  # where saved notice pages are stored: they are no files of the portal
)
_PPIP, _EGP = "PPIP", "EGP"


@dataclass(frozen=True)
class Download:
    portal: str
    portal_doc_id: str | None  # None: given by hand
    document: Document
    name: str
    url: str | None

    @property
    def slot(self) -> tuple[str, str]:
        """One place on the portal. An e-GP id ends with the version of the notice it was
        fetched for (ADR 0032), so the same place has a new id after a change."""
        if self.portal_doc_id is None:
            return self.portal, f"document {self.document.pk}"
        if self.portal == _EGP and ":" in self.portal_doc_id:
            return self.portal, self.portal_doc_id.rpartition(":")[0]
        return self.portal, self.portal_doc_id


@dataclass(frozen=True)
class PortalFiles:
    current: tuple[Download, ...]
    replaced: tuple[Download, ...]  # downloaded, but the portal no longer shows them
    missing: tuple[str, ...]  # the portal lists them, but they were not downloaded


def portal_files(tender: Tender) -> PortalFiles:
    downloads = _downloads(tender)
    sources = TenderSource.objects.filter(tender=tender).order_by("first_seen_at", "pk")
    portals = [source.portal for source in sources]
    listed = {
        s.portal: _listed(s.raw_json)
        for s in sources
        if s.portal == _PPIP and "documents" in (s.raw_json or {})
    }
    newest = {d.slot: d for d in downloads}
    current = [
        d
        for d in downloads
        if newest[d.slot] is d
        and (d.portal not in listed or d.portal_doc_id in (None, *listed[d.portal]))
    ]

    def place(download: Download) -> tuple[int, int]:
        ids = list(listed.get(download.portal, ()))
        doc_id = download.portal_doc_id
        return (
            portals.index(download.portal)
            if download.portal in portals
            else len(portals),
            ids.index(doc_id) if doc_id in ids else len(ids),
        )

    shown = {d.document.pk for d in current}
    gone = {d.document.pk: d for d in downloads if d.document.pk not in shown}
    had = {(d.portal, d.portal_doc_id) for d in downloads}
    return PortalFiles(
        current=tuple(sorted(current, key=place)),  # else in the order of the downloads
        replaced=tuple(gone.values()),
        missing=tuple(
            f"{portal}: {title}"
            for portal, files in listed.items()
            for doc_id, title in files.items()
            if (portal, doc_id) not in had
        ),
    )


def _downloads(tender: Tender) -> list[Download]:
    documents = {
        d.pk: d
        for d in Document.objects.filter(tender=tender).order_by("pk")
        if not d.storage_key.startswith(PAGES)
    }
    entries = AuditLog.objects.filter(
        action=audit.Action.DOWNLOAD, entity="document", details__tender_id=tender.pk
    ).order_by("id")
    found = [
        _download(documents[int(pk)], details)
        for pk, details in entries.values_list("entity_id", "details")
        if int(pk) in documents
    ]
    known = {d.document.pk for d in found}
    found += [
        _download(document, {})
        for pk, document in documents.items()
        if pk not in known and document.pack_path is None
    ]
    # A file given by hand that the portal gave as well is the portal's.
    from_portal = {d.document.pk for d in found if d.portal_doc_id is not None}
    return [
        d
        for d in found
        if d.portal_doc_id is not None or d.document.pk not in from_portal
    ]


def _download(document: Document, details: Mapping[str, Any]) -> Download:
    return Download(
        portal=details.get("portal") or document.portal or "",
        portal_doc_id=details.get("portal_doc_id")
        if details
        else document.portal_doc_id,
        document=document,
        name=details.get("name") or _older_name(document),
        url=details.get("source_url") or document.source_url,
    )


def _older_name(document: Document) -> str:
    """For a download from before its name was recorded: from its address, else its title."""
    name = unquote(PurePosixPath(urlsplit(document.source_url or "").path).name)
    if PurePosixPath(name).suffix:
        return name
    title = document.title or "document"
    ext = PurePosixPath(document.storage_key).suffix
    return title if ext == ".bin" or title.lower().endswith(ext) else title + ext


def _listed(record: Mapping[str, Any]) -> dict[str, str]:
    """PPIP's record names its files: the tender's, then its addenda's. Id to title."""
    addenda: Iterable[Mapping[str, Any]] = record.get("addenda") or ()
    files = list(record.get("documents") or ())
    for addendum in addenda:
        files += addendum.get("documents") or ()
    return {str(f["id"]): f.get("description") or f.get("url") or "" for f in files}
