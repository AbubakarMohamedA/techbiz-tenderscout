"""From a stored ZIP to one `document` row per file (FR-071, ADR 0015)."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from django.db import transaction
from django.utils import timezone

from common.storage import object_store_from_settings
from tenderscout.db.models import Document, KnownTemplate, Tender
from tenderscout.documents.errors import ArchiveRefused, DocumentError
from tenderscout.documents.filetype import FileType
from tenderscout.documents.packs import Pack, PackFile
from tenderscout.documents.process import audit_reading
from tenderscout.documents.scan import check_for_viruses
from tenderscout.documents.templates import known_templates
from tenderscout.parser import client

_EGP = "EGP"


def store_pack(document_id: int) -> list[int]:
    """Give every file of the ZIP in this row a row of its own; return their ids.

    A tender has one row per content: the same bytes twice in a pack, or again in a later ZIP, are
    one row. A pack that is refused raises a DocumentError, which is audited."""
    source = Document.objects.get(pk=document_id)
    tender_id = source.tender_id
    if tender_id is None:
        raise ValueError(f"document {document_id} has no tender: its files need one")
    store = object_store_from_settings()
    data = store.get(source.storage_key)
    portal = source.portal or _EGP
    year = timezone.localtime(source.downloaded_at).year  # None: now
    with TemporaryDirectory(prefix="tenderscout-pack-") as name:
        try:
            pack = _read(source, data, Path(name))
        except DocumentError as error:
            audit_reading(source, outcome=type(error).__name__, reason=str(error))
            raise
        # The same bytes twice are one document: the first one counts.
        files = {file.sha256: file for file in reversed(pack.files)}
        keys = {
            sha: store.put_document(
                portal,
                year,
                tender_id,
                file.member.path.read_bytes(),
                _ext(file),
            ).key
            for sha, file in files.items()
        }
    return _save(source, pack, files, keys)


def _read(source: Any, data: bytes, work: Path) -> Pack:
    if source.pack_path:
        raise ArchiveRefused("an archive inside an archive is not opened")
    check_for_viruses(data)
    return client.read_pack(data, work)


def _ext(file: PackFile) -> str:
    return file.file_type.name.lower() if file.file_type else "bin"


def _save(
    source: Any, pack: Pack, files: dict[str, PackFile], keys: dict[str, str]
) -> list[int]:
    templates = known_templates(list(files))
    with transaction.atomic():
        # One writer at a time per tender, so two ZIPs never add the same file twice.
        tender = Tender.objects.select_for_update().get(pk=source.tender_id)
        if pack.doc_family:
            tender.doc_family = pack.doc_family
            tender.save(update_fields=["doc_family"])
        Document.objects.filter(pk=source.pk).update(mime_type=FileType.ZIP.value)
        stored = {
            row.sha256: row
            for row in Document.objects.filter(tender=tender, sha256__in=list(files))
        }
        ids = [
            _save_row(
                stored.get(sha)
                or Document(
                    tender=tender,
                    portal=source.portal,
                    sha256=sha,
                    storage_key=keys[sha],
                ),
                file,
                templates.get(sha),
            )
            for sha, file in files.items()
        ]
        audit_reading(
            source,
            outcome="PACK_READ",
            files=len(pack.files),
            documents=len(files),
            doc_family=pack.doc_family,
            scoring=pack.scoring,
            known_templates=len(templates),
            forms_without_title=sum(
                f.is_workbook_form and not f.form_title for f in pack.files
            ),
        )
    return sorted(ids)


def _save_row(row: Any, file: PackFile, template: KnownTemplate | None) -> int:
    # A file that the portal also lists itself keeps the portal's name for it.
    if row.portal_doc_id is None:
        row.title = file.title
        row.doc_type = file.doc_type
    row.mime_type = file.file_type.value if file.file_type else None
    row.origin = file.origin
    row.pack_path = file.member.name
    row.form_id = file.form_id
    row.form_title = file.form_title
    row.template = template
    row.save()
    return int(row.pk)
