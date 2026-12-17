"""Attachments over several e-mails when one would be too large (§14.5, size handling)."""

from __future__ import annotations

import io
import zipfile
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace

ZIP = "application/zip"
# base64 in an e-mail: 57 bytes become 76 characters and CRLF
_LINE, _ENCODED_LINE = 57, 78
_HEADERS = 1_000  # of one attachment: its name may be encoded, and is then long
_PER_FILE, _ZIP_END = 76, 22  # a ZIP's two headers of a file, without its name


@dataclass(frozen=True)
class Attachment:
    name: str
    data: bytes
    mime: str


@dataclass(frozen=True)
class Document:
    """One of the portal's files, as it is in the bundle's ZIP."""

    info: zipfile.ZipInfo
    data: bytes

    @property
    def name(self) -> str:
        return self.info.filename


@dataclass(frozen=True)
class Part:
    """What one e-mail carries. Its documents travel in one ZIP."""

    files: tuple[Attachment, ...] = ()
    documents: tuple[Document, ...] = ()

    @property
    def size(self) -> int:
        size = sum(_encoded(len(file.data)) for file in self.files)
        if self.documents:
            size += _encoded(_ZIP_END + sum(_zipped(d) for d in self.documents))
        return size

    @property
    def names(self) -> list[str]:
        return [file.name for file in self.files] + [d.name for d in self.documents]

    def plus(self, item: Attachment | Document) -> Part:
        if isinstance(item, Attachment):
            return replace(self, files=(*self.files, item))
        return replace(self, documents=(*self.documents, item))


def split(
    files: Sequence[Attachment],
    documents: Sequence[Document],
    *,
    first: int,
    later: int,
) -> list[Part]:
    """At least one part. `first` and `later` are the bytes that the first e-mail, which has the
    long body, and the others have room for. Each item goes into the first part it fits in."""
    parts = [Part()]
    items: list[Attachment | Document] = [*files, *documents]
    for item in items:
        for piece in _pieces(item, later):
            for number, part in enumerate(parts):
                if part.plus(piece).size <= (later if number else first):
                    parts[number] = part.plus(piece)
                    break
            else:
                parts.append(Part().plus(piece))
    return parts


def room(size: int) -> int:
    """What `first` and `later` of `split` are for a channel that takes files of this many bytes
    and does not encode them."""
    return _encoded(size)


def zip_of(documents: Sequence[Document]) -> bytes:
    """Stored without compression, as in the bundle (ADR 0029)."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as archive:
        for document in documents:
            info = zipfile.ZipInfo(document.name, document.info.date_time)
            info.external_attr = document.info.external_attr
            archive.writestr(info, document.data)
    return out.getvalue()


def _pieces(item: Attachment | Document, later: int) -> Iterator[Attachment | Document]:
    """The item, or, when no e-mail can hold it, a ZIP of it cut into numbered pieces."""
    if Part().plus(item).size <= later:
        yield item
        return
    if isinstance(item, Attachment):
        item = Document(zipfile.ZipInfo(item.name), item.data)
    archive = zip_of([item])
    step = max(1, (later - _HEADERS) // _ENCODED_LINE) * _LINE
    for number, start in enumerate(range(0, len(archive), step), start=1):
        name = f"{item.name}.zip.{number:03d}"
        yield Attachment(
            name, archive[start : start + step], "application/octet-stream"
        )


def _encoded(size: int) -> int:
    return -(-size // _LINE) * _ENCODED_LINE + _HEADERS


def _zipped(document: Document) -> int:
    return _PER_FILE + 2 * len(document.name.encode()) + len(document.data)
