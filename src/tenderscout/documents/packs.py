"""Reads a ZIP from a portal into labelled files (FR-071, ADR 0015).

e-GP gives one ZIP per tender with a fixed set of folders. The folder says who a file comes from,
the content what it is: e-GP's own document by its footer, a form by the title in its sheet. A file
of an unknown layout counts as the entity's own (`PE`), so that it is always read.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path, PurePosixPath

from common.storage import sha256_hex
from tenderscout.documents.archive import Member, unpack
from tenderscout.documents.errors import DocumentError
from tenderscout.documents.filetype import FileType, detect
from tenderscout.documents.forms import MARK_SCORE, form_id, read_forms
from tenderscout.documents.text import first_pages


class Origin(StrEnum):
    """Who made the file (`document.origin`)."""

    PE = "PE"
    PPRA_TEMPLATE = "PPRA_TEMPLATE"
    EGP_GENERATED = "EGP_GENERATED"


class DocType(StrEnum):
    """`document.doc_type`. Forms are OTHER, or PRICE_SCHEDULE: `form_id` tells them apart."""

    TENDER_DOCUMENT = "TENDER_DOCUMENT"
    NOTICE = "NOTICE"
    ADDENDUM = "ADDENDUM"
    TOR = "TOR"
    BOQ = "BOQ"
    PRICE_SCHEDULE = "PRICE_SCHEDULE"
    OTHER = "OTHER"


class DocFamily(StrEnum):
    """The standard document a tender is written on (`tender.doc_family`). Packs only show the
    three PPRA ones."""

    PPRA_IS = "PPRA_IS"
    PPRA_NONCONSULT = "PPRA_NONCONSULT"
    PPRA_RFQ = "PPRA_RFQ"
    WB_SPD = "WB_SPD"
    ENTITY = "ENTITY"


# Without one the tender is judged yes or no: that is information, not an error.
NO_SCORING = "no scoring workbook"
_SCORING = "scoring workbook"

# The footer e-GP prints on the document it generates, and how clause 1 of each template starts.
_GENERATED = "GENERATED ELECTRONICALLY FROM THE EGP KENYA PORTAL"
_FIRST_PAGES = 6
_FAMILIES = {
    "SUPPLY AND INSTALLATION OF THE INFORMATION SYSTEM": DocFamily.PPRA_IS,
    "FOR THE DELIVERY OF NON-CONSULTING SERVICES": DocFamily.PPRA_NONCONSULT,
    "STANDARD FORMS IN THIS RFQ": DocFamily.PPRA_RFQ,
}

# Folder names can be cut, so only their beginnings are compared.
_FORM_FOLDERS = ("BIDDING FORM", "EVALUATION AND QUALIFICATION")
_PRICE_FOLDER = "FINANCIAL"
_PPRA_FOLDERS = ("DOCUMENT UPLOAD BY PPRA", "CONTRACT & OTHER FORMS")
_REQUIREMENTS_FOLDER = "SCHEDULE OF REQUIREMENT"
# e-GP adds this file to every pack.
_SELF_DECLARATION = "SELF-DECLARATION FORMS SD1 AND SD2.DOCX"

# The entity's own files, by words of their name; the first match counts.
_NAMES = [
    (doc_type, re.compile(pattern))
    for doc_type, pattern in (
        (DocType.ADDENDUM, r"ADDENDUM|CORRIGENDUM|CLARIFICATION"),
        (DocType.BOQ, r"\bBOQ\b|BILLS? OF QUANTIT"),
        (DocType.PRICE_SCHEDULE, r"PRICE SCHEDULE"),
        (DocType.NOTICE, r"INVITATION|NOTICE|\bITT\b"),
        (DocType.TOR, r"TERMS OF REFERENCE|\bTORS?\b|SPECIFICATION|TECHNICAL REQ"),
    )
]


@dataclass(frozen=True)
class PackFile:
    member: Member  # its path in the pack as written there, and where it is now
    sha256: str
    file_type: FileType | None  # None: a type the bot does not read
    title: str  # one clean line: the form's title, or the file name
    origin: Origin
    doc_type: DocType
    form_id: str | None = None
    form_title: str | None = None

    @property
    def is_workbook_form(self) -> bool:
        return (
            self.origin is Origin.EGP_GENERATED and self.file_type is not FileType.PDF
        )


@dataclass(frozen=True)
class Pack:
    files: list[PackFile]
    doc_family: DocFamily | None

    @property
    def scoring_workbook(self) -> PackFile | None:
        return next((f for f in self.files if f.form_id == MARK_SCORE), None)

    @property
    def scoring(self) -> str:
        return _SCORING if self.scoring_workbook else NO_SCORING


def read_pack(archive: Path, folder: Path) -> Pack:
    """Unpack `archive` into the empty folder `folder` and label every file. A file that cannot be
    read is labelled by its place; only an archive that breaks a rule of `unpack` is refused."""
    files = [_label(member) for member in unpack(archive, folder)]
    main = next((f for f in files if f.doc_type is DocType.TENDER_DOCUMENT), None)
    return Pack(files, _family(main) if main else None)


def _label(member: Member) -> PackFile:
    path = PurePosixPath(member.name.replace("\\", "/"))
    folders = [part.upper() for part in path.parts[:-1]]
    file_type = _type(member.path)
    form = None
    if any(part.startswith(_FORM_FOLDERS) for part in folders[:1]):
        origin = Origin.EGP_GENERATED
        prices = _PRICE_FOLDER in folders
        doc_type = DocType.PRICE_SCHEDULE if prices else DocType.OTHER
        form = _form_title(member.path)
    elif not folders and _GENERATED in _beginning(member.path):
        origin, doc_type = Origin.EGP_GENERATED, DocType.TENDER_DOCUMENT
    elif _is_ppra(folders, path.name):
        origin, doc_type = Origin.PPRA_TEMPLATE, DocType.OTHER
    else:
        origin, doc_type = Origin.PE, _type_by_name(folders, path.name)
    return PackFile(
        member=member,
        sha256=sha256_hex(member.path.read_bytes()),
        file_type=file_type,
        title=form or _clean_name(path),
        origin=origin,
        doc_type=doc_type,
        form_id=form_id(form),
        form_title=form,
    )


def _type(path: Path) -> FileType | None:
    try:
        return detect(path)
    except DocumentError:
        return None


def _form_title(path: Path) -> str | None:
    """Cell B1 of the first sheet: the file name is cut and says too little."""
    try:
        return read_forms(path)[0].title
    except DocumentError, IndexError:
        return None


def _beginning(path: Path) -> str:
    try:
        return " ".join(first_pages(path, _FIRST_PAGES).upper().split())
    except DocumentError:
        return ""


def _family(main: PackFile) -> DocFamily | None:
    text = _beginning(main.member.path)
    return next((family for words, family in _FAMILIES.items() if words in text), None)


def _is_ppra(folders: list[str], name: str) -> bool:
    by_folder = any(part.startswith(_PPRA_FOLDERS) for part in folders)
    return by_folder or name.upper() == _SELF_DECLARATION


def _type_by_name(folders: list[str], name: str) -> DocType:
    words = re.sub(r"[_\s]+", " ", name.upper())
    for doc_type, rule in _NAMES:
        if rule.search(words):
            return doc_type
    in_schedule = any(part.startswith(_REQUIREMENTS_FOLDER) for part in folders)
    return DocType.TOR if in_schedule else DocType.OTHER


def _clean_name(path: PurePosixPath) -> str:
    """The file name for people: no extension, tabs, double spaces or invisible characters."""
    words = " ".join(path.stem.split())
    return "".join(c for c in words if unicodedata.category(c)[0] != "C") or "file"
