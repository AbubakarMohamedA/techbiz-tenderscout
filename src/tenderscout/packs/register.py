"""The document register (§13.2 annex A, §13.5): every file with its short ID, TD-1, TD-2, and
TD-2.1 for the files inside a ZIP. The IDs follow the portal's order."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

from common.storage import ObjectStore, StorageIntegrityError, sha256_hex
from tenderscout.db.models import Document, Tender
from tenderscout.documents.errors import DocumentError, InfectedFile
from tenderscout.documents.scan import check_for_viruses
from tenderscout.packs.files import PAGES, Download, portal_files
from tenderscout.parser import client
from tenderscout.parser.wire import Listed

NOTICE = "Notice"  # the label of a saved notice page


@dataclass(frozen=True)
class Entry:
    label: str | None  # None: the portal no longer shows it
    name: str  # as on the portal, or the path inside the ZIP
    sha256: str
    portal: str
    document: Document | None  # None: a file in a ZIP that was not processed
    url: str | None = None
    size: int | None = None
    path: Path | None = None  # a copy on this machine: the portal's own files only
    note: str = ""
    kept_out: bool = False  # not known to be clean: in no ZIP and no e-mail


@dataclass(frozen=True)
class Register:
    entries: tuple[Entry, ...]
    notices: tuple[Entry, ...]
    replaced: tuple[Entry, ...]
    missing: tuple[str, ...]  # listed on the portal, not downloaded

    @property
    def files(self) -> tuple[Entry, ...]:
        """The portal's documents, without what is inside its ZIPs."""
        return tuple(entry for entry in self.entries if entry.path)

    @property
    def kept_out(self) -> tuple[Entry, ...]:
        """On the portal, but not passed on: see the note of each."""
        return tuple(entry for entry in self.entries if entry.kept_out)

    def find(self, sha256: str) -> Entry | None:
        everything = (*self.entries, *self.notices, *self.replaced)
        return next((e for e in everything if e.sha256 == sha256), None)

    def label(self, sha256: str) -> str | None:
        """What a citation calls this document."""
        entry = self.find(sha256)
        return entry.label if entry else None


def read_register(tender: Tender, store: ObjectStore, folder: Path) -> Register:
    """Copies the portal's files to `folder`. One that is lost or damaged in storage is an error:
    a bundle that silently lacks a file would be worse than none."""
    files = portal_files(tender)
    known = {d.sha256: d for d in Document.objects.filter(tender=tender)}
    entries: list[Entry] = []
    for number, download in enumerate(files.current, start=1):
        entries += _with_contents(f"TD-{number}", download, store, folder, known)
    pages = Document.objects.filter(tender=tender, storage_key__startswith=PAGES)
    newest = {page.portal: page for page in pages.order_by("pk")}
    return Register(
        entries=tuple(entries),
        notices=tuple(_notice(p, NOTICE) for p in newest.values()),
        replaced=(
            *(_replaced(d) for d in files.replaced),
            *(_notice(p, None) for p in pages if p not in newest.values()),
        ),
        missing=files.missing,
    )


def fetch(store: ObjectStore, document: Document, name: str, folder: Path) -> Path:
    """The stored file, under a name of our own, checked against its recorded SHA-256."""
    path = folder / f"document-{document.pk}"
    if not path.exists():
        data = store.get(document.storage_key)
        if sha256_hex(data) != document.sha256:
            raise StorageIntegrityError(
                f"{name} ({document.storage_key}) is not the file that was downloaded"
            )
        path.write_bytes(data)
    return path


def _with_contents(
    label: str,
    download: Download,
    store: ObjectStore,
    folder: Path,
    known: dict[str, Document],
) -> Iterator[Entry]:
    """The file, then what is in it when it is a ZIP."""
    document = download.document
    path = fetch(store, document, download.name, folder)
    note, inside = "", []
    try:
        check_for_viruses(path.read_bytes())
    except DocumentError as error:
        # Never passed on to people (ADR 0052); the register says that it exists.
        infected = isinstance(error, InfectedFile)
        warning = " Do not open it on the portal either." if infected else ""
        yield Entry(
            label,
            download.name,
            document.sha256,
            download.portal,
            document,
            download.url,
            path.stat().st_size,
            note=f"Kept out: {error}.{warning}",
            kept_out=True,
        )
        return
    try:
        listed = client.contents(path.read_bytes()) or []
        inside = list(_contents(label, download.portal, listed, known))
    except DocumentError as error:
        # Not a type the bot reads, or a ZIP that is not safe to open: it is kept as it is.
        if path.read_bytes()[:2] == b"PK":
            note = f"Its contents could not be listed: {error}"
    yield Entry(
        label,
        download.name,
        document.sha256,
        download.portal,
        document,
        download.url,
        path.stat().st_size,
        path,
        note,
    )
    yield from inside


def _contents(
    label: str, portal: str, listed: Iterable[Listed], known: dict[str, Document]
) -> Iterator[Entry]:
    for number, member in enumerate(listed, start=1):
        yield Entry(
            f"{label}.{number}",
            member.name,
            member.sha256,
            portal,
            known.get(member.sha256),
            size=member.size,
        )


def _replaced(download: Download) -> Entry:
    document = download.document
    return Entry(
        None, download.name, document.sha256, download.portal, document, download.url
    )


def _notice(page: Document, label: str | None) -> Entry:
    name = page.title or "Tender notice"
    return Entry(label, name, page.sha256, page.portal or "", page, page.source_url)
