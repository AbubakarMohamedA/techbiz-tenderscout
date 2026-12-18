"""The tender bundle (§13.6, ADR 0029): everything about one tender, as the email and Telegram
deliver it. Two ZIPs go to object storage: the portal's documents exactly as downloaded, and the
full bundle, which holds them too.
"""

from __future__ import annotations

import shutil
import zipfile
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from django.utils import timezone

from common import storage_keys
from common.storage import ObjectStore, object_store_from_settings
from tenderscout.db.models import Document, ProcessingLedger, Tender, TenderBundle
from tenderscout.packs.names import file_name, last_part, ref_part
from tenderscout.packs.notice import notice_files, notices
from tenderscout.packs.register import Register, fetch, read_register
from tenderscout.packs.requirements import write_requirements
from tenderscout.packs.summary import readme

_ZIP = "application/zip"
_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@dataclass(frozen=True)
class Bundle:
    row: TenderBundle
    register: Register


@dataclass(frozen=True)
class _Part:
    """One file in a ZIP."""

    name: str
    source: Path
    at: datetime | None = None  # when it was downloaded; None: made now


def build_bundle(tender_id: int, store: ObjectStore | None = None) -> Bundle:
    """Make and store the bundle of the tender's present version. Call it after the verdict
    (and the draft, when there is one). A second call for the same version replaces the first.
    A file that is lost or damaged in storage raises a StorageError, and nothing is recorded."""
    store = store or object_store_from_settings()
    tender = Tender.objects.select_related("pe").get(pk=tender_id)
    version = pack_version(tender_id)
    ref = ref_part(tender.tender_ref, tender_id)
    keys = {
        "portal_docs_zip_key": storage_keys.portal_documents_zip(
            tender_id, version, ref
        ),
        "bundle_zip_key": storage_keys.tender_bundle_zip(tender_id, version, ref),
        "requirements_xlsx_key": storage_keys.requirements_xlsx(
            tender_id, version, ref
        ),
    }
    with TemporaryDirectory(prefix="tenderscout-bundle-") as name:
        folder = Path(name)
        register = read_register(tender, store, folder)
        documents = _numbered(
            (e.name, e.path, e.document.downloaded_at if e.document else None)
            for e in register.files
            if e.path
        )
        sheet = folder / "requirements.xlsx"
        write_requirements(tender, register, sheet)
        parts = [
            *(_moved("01_Portal_Documents", part) for part in documents),
            *_notice_parts(tender, register, store, folder),
            *_draft_part(tender_id, version, ref, store, folder),
            _Part(f"04_Requirements/requirements_{ref}.xlsx", sheet),
            *_addenda(tender, register, store, folder),
        ]
        summary = folder / "readme.html"
        page = readme(tender, version, register, notices(tender))
        summary.write_text(page, encoding="utf-8")

        zipped = folder / "out.zip"
        if documents:
            _write_zip(zipped, documents)
            store.put(keys["portal_docs_zip_key"], zipped.read_bytes(), _ZIP)
        top = f"{ref}_TenderBundle"
        everything = [_Part("00_README.html", summary), *parts]
        _write_zip(zipped, [_moved(top, part) for part in everything])
        store.put(keys["bundle_zip_key"], zipped.read_bytes(), _ZIP)
        store.put(keys["requirements_xlsx_key"], sheet.read_bytes(), _XLSX)
    row, _ = TenderBundle.objects.update_or_create(
        tender=tender,
        version=version,
        defaults=keys if documents else keys | {"portal_docs_zip_key": None},
    )
    return Bundle(row, register)


def pack_version(tender_id: int) -> int:
    """The pack version of the read-once ledger (ADR 0036): +1 for each change."""
    entry = ProcessingLedger.objects.filter(tender_id=tender_id).first()
    return entry.evaluations if entry else 1


def _numbered(files: Iterable[tuple[str, Path, datetime | None]]) -> list[_Part]:
    """In this order, with a prefix of two digits, or more when there are more than 99."""
    listed = list(files)
    digits = max(2, len(str(len(listed))))
    return [
        _Part(f"{number:0{digits}d}_{file_name(name)}", path, at)
        for number, (name, path, at) in enumerate(listed, start=1)
    ]


def _moved(folder: str, part: _Part) -> _Part:
    return _Part(f"{folder}/{part.name}", part.source, part.at)


def _notice_parts(
    tender: Tender, register: Register, store: ObjectStore, folder: Path
) -> list[_Part]:
    return [
        _Part(f"02_Portal_Notice/{name}", path)
        for notice in notices(tender)
        for name, path in notice_files(notice, register, tender.title, store, folder)
    ]


def _draft_part(
    tender_id: int, version: int, ref: str, store: ObjectStore, folder: Path
) -> list[_Part]:
    """The draft of this version, once something writes one (FR-054)."""
    row = TenderBundle.objects.filter(tender_id=tender_id, version=version).first()
    if row is None or not row.draft_key:
        return []
    path = folder / "draft.docx"
    path.write_bytes(store.get(row.draft_key))
    return [_Part(f"03_Draft/TechBiz_Bid_Draft_{ref}_v{version}.docx", path)]


def _addenda(
    tender: Tender, register: Register, store: ObjectStore, folder: Path
) -> list[_Part]:
    """Copies, in the order received: those the portal lists and those inside its ZIPs."""
    rows = Document.objects.filter(tender=tender, doc_type="ADDENDUM")
    found = []
    for document in rows.order_by("downloaded_at", "pk"):
        entry = register.find(document.sha256)
        if entry and entry.label and not entry.kept_out:
            name = last_part(entry.name)
            path = fetch(store, document, name, folder)
            found.append((name, path, document.downloaded_at))
    return [_moved("05_Addenda", part) for part in _numbered(found)]


def _write_zip(target: Path, parts: Iterable[_Part]) -> None:
    """Stored, not compressed: §13.4 leaves the portal's documents as they are, and PDF and
    Office files would hardly get smaller."""
    with zipfile.ZipFile(target, "w", zipfile.ZIP_STORED) as out:
        for part in parts:
            at = timezone.localtime(part.at)  # None: now
            info = zipfile.ZipInfo(part.name, at.timetuple()[:6])
            info.external_attr = 0o100644 << 16
            info.file_size = part.source.stat().st_size
            with part.source.open("rb") as source, out.open(info, "w") as file:
                shutil.copyfileobj(source, file)
