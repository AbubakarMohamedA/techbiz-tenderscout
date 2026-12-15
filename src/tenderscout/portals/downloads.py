"""Downloaded files (§6.2.1, R8): hashed, uploaded, recorded, and never fetched a second time."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath

from django.db import transaction
from django.utils import timezone

from common.storage import ObjectStore
from tenderscout import audit
from tenderscout.db.models import AuditLog, Document

MAX_EXTENSION = 10


@dataclass(frozen=True)
class PortalFile:
    """A file the portal offers. `portal_doc_id` is the portal's own id for it, or the stable
    key the adapter makes when the portal gives none."""

    tender_id: int
    portal_doc_id: str
    title: str | None = None
    doc_type: str | None = None


@dataclass(frozen=True)
class Fetched:
    data: bytes
    name: str
    url: str


def extension(name: str) -> str:
    """From the file's name; the real type is found by reading the file (§6.3)."""
    value = PurePosixPath(name).suffix.removeprefix(".").lower()
    usable = value.isascii() and value.isalnum() and len(value) <= MAX_EXTENSION
    return value if usable else "bin"


def known(portal: str, file: PortalFile) -> Document | None:
    """The document this file became in an earlier download, or None."""
    document = Document.objects.filter(
        portal=portal, portal_doc_id=file.portal_doc_id
    ).first()
    if document is not None:
        return document
    # Equal bytes under a second id have no row of their own (UNIQUE tender_id, sha256):
    # the audit log says which document they are.
    entry = (
        AuditLog.objects.filter(
            action=audit.Action.DOWNLOAD,
            entity="document",
            details__portal=portal,
            details__portal_doc_id=file.portal_doc_id,
        )
        .order_by("-id")
        .first()
    )
    return Document.objects.filter(pk=entry.entity_id).first() if entry else None


def keep(
    store: ObjectStore, portal: str, file: PortalFile, fetched: Fetched
) -> Document:
    """Upload the file, then record it and its download together."""
    year = timezone.localtime().year
    stored = store.put_document(
        portal, year, file.tender_id, fetched.data, extension(fetched.name)
    )
    with transaction.atomic():
        document, _ = Document.objects.get_or_create(
            tender_id=file.tender_id,
            sha256=stored.sha256,
            defaults={
                "portal": portal,
                "portal_doc_id": file.portal_doc_id,
                "doc_type": file.doc_type,
                "title": file.title,
                "source_url": fetched.url,
                "storage_key": stored.key,
            },
        )
        audit.record(
            audit.Action.DOWNLOAD,
            actor=audit.SYSTEM,
            entity="document",
            entity_id=document.pk,
            tender_id=file.tender_id,
            details={
                "portal": portal,
                "portal_doc_id": file.portal_doc_id,
                "source_url": fetched.url,
                "sha256": stored.sha256,
            },
        )
    return document
