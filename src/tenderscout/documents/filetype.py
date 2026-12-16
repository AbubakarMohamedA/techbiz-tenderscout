"""The type of a file, from its first bytes and its inner structure, never its name (§6.3 step 1)."""

from __future__ import annotations

import zipfile
from enum import StrEnum
from pathlib import Path

import olefile

from tenderscout.documents.errors import UnsupportedDocument

_HEAD = 1024  # a PDF header may follow up to this many bytes of other data


class FileType(StrEnum):
    """The types the bot reads, by MIME type."""

    PDF = "application/pdf"
    DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    DOC = "application/msword"
    XLS = "application/vnd.ms-excel"
    RTF = "application/rtf"
    ZIP = "application/zip"


def detect(path: Path) -> FileType:
    with path.open("rb") as file:
        head = file.read(_HEAD)
    if head.startswith(b"PK\x03\x04"):
        return _zip_type(path)
    if head.startswith(olefile.MAGIC):
        return _ole_type(path)
    if head.startswith(b"{\\rtf"):
        return FileType.RTF
    if b"%PDF-" in head:
        return FileType.PDF
    raise UnsupportedDocument("not a PDF, Word, Excel, RTF or ZIP file")


def _zip_type(path: Path) -> FileType:
    """Modern Office files are ZIPs with a content-type list and a main part."""
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
    except zipfile.BadZipFile:
        return FileType.ZIP  # damaged: unpack() says so
    if "[Content_Types].xml" in names:
        if "word/document.xml" in names:
            return FileType.DOCX
        if "xl/workbook.xml" in names:
            return FileType.XLSX
    return FileType.ZIP


def _ole_type(path: Path) -> FileType:
    """Old Office files share one container; its main stream tells them apart."""
    try:
        with olefile.OleFileIO(str(path)) as ole:
            if ole.exists("EncryptedPackage"):
                raise UnsupportedDocument("the Office file needs a password")
            if ole.exists("WordDocument"):
                return FileType.DOC
            if ole.exists("Workbook") or ole.exists("Book"):
                return FileType.XLS
    except (OSError, ValueError, IndexError) as error:
        raise UnsupportedDocument("the Office file is damaged") from error
    raise UnsupportedDocument("an Office file that is neither Word nor Excel")
