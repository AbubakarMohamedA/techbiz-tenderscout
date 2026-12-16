"""The text of a document, page by page (§6.3 steps 2 and 3, ADR 0014).

Word and RTF files become PDF, so every text has a page to cite. Workbooks are read by sheet: the
sheet's number is the page. PDF pages with almost no text go through OCR.
"""

from __future__ import annotations

import re
import shutil
import warnings
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import openpyxl
import pymupdf

from tenderscout.documents import programs
from tenderscout.documents.archive import check_size
from tenderscout.documents.errors import (
    ArchiveFound,
    DocumentError,
    UnsupportedDocument,
)
from tenderscout.documents.filetype import FileType, detect

MIN_PAGE_CHARS = 50
CELL_SEPARATOR = " | "
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\ud800-\udfff]")
_PDF_ERRORS = (RuntimeError, ValueError, pymupdf.mupdf.FzErrorBase)
_GAP = re.compile(r"[ \t\xa0]{2,}")


@dataclass(frozen=True)
class Page:
    number: int
    text: str
    ocr: bool = False
    title: str | None = None  # the sheet's name in a workbook


@dataclass(frozen=True)
class Content:
    file_type: FileType
    pages: list[Page]

    @property
    def ocr_used(self) -> bool:
        return any(page.ocr for page in self.pages)


def read_document(path: Path, workdir: Path) -> Content:
    """Read one file. Temporary files go into a folder of their own below `workdir`."""
    file_type = detect(path)
    if file_type is FileType.ZIP:
        raise ArchiveFound("an archive: unpack it and read its files")
    if file_type in (FileType.DOCX, FileType.XLSX):
        check_size(path)
    with TemporaryDirectory(dir=workdir) as name:
        work = Path(name)
        # The programs see a name the bot chose, not the portal's.
        source = work / f"source.{file_type.name.lower()}"
        shutil.copyfile(path, source)
        if file_type in (FileType.XLS, FileType.XLSX):
            if file_type is FileType.XLS:
                source = programs.convert(source, "xlsx", work)
            return Content(file_type, _read_sheets(source))
        if file_type is not FileType.PDF:
            source = programs.convert(source, "pdf", work)
        return Content(file_type, _read_pdf(source, work))


def clean(text: str) -> str:
    """Text PostgreSQL can store, without empty lines; wide gaps (columns) become two spaces."""
    lines = (
        _GAP.sub("  ", _CONTROL.sub("", line)).strip() for line in text.split("\n")
    )
    return "\n".join(line for line in lines if line)


def _read_sheets(path: Path) -> list[Page]:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # e-GP's workbooks have no default style
            # Read as a stream: a lone cell in the last row and column must not fill the memory.
            book = openpyxl.load_workbook(path, read_only=True, data_only=True)
            with closing(book):
                return [
                    Page(number, _sheet_text(sheet), title=sheet.title)
                    for number, sheet in enumerate(book.worksheets, start=1)
                ]
    except Exception as error:  # openpyxl lets many kinds through for a damaged file
        raise DocumentError("the workbook is damaged") from error


def _sheet_text(sheet: Any) -> str:
    sheet.reset_dimensions()  # some files declare A1 as the whole size
    rows = []
    for row in sheet.iter_rows(values_only=True):
        cells = [" ".join(str(value).split()) for value in row if value is not None]
        rows.append(CELL_SEPARATOR.join(cell for cell in cells if cell))
    return clean("\n".join(rows))


@contextmanager
def _open_pdf(path: Path) -> Iterator[Any]:
    try:
        pdf = pymupdf.open(path, filetype="pdf")
    except _PDF_ERRORS as error:
        raise DocumentError("the PDF is damaged") from error
    with pdf:
        if pdf.needs_pass:
            raise UnsupportedDocument("the PDF needs a password")
        if pdf.page_count == 0:
            raise DocumentError("the PDF has no pages")
        yield pdf


def first_pages(path: Path, count: int) -> str:
    """The text layer of the first pages of a PDF, to see what kind of document it is."""
    with _open_pdf(path) as pdf:
        pages = range(min(count, pdf.page_count))
        return "\n".join(_page_texts([pdf[number] for number in pages]))


def _page_texts(pdf: Any) -> list[str]:
    try:
        return [clean(page.get_text("text", sort=True)) for page in pdf]
    except _PDF_ERRORS as error:
        raise DocumentError("the PDF is damaged") from error


def _read_pdf(path: Path, work: Path) -> list[Page]:
    with _open_pdf(path) as pdf:
        texts = _page_texts(pdf)
        low = [n for n, text in enumerate(texts) if len(text) < MIN_PAGE_CHARS]
        scanned = _ocr_texts(pdf, texts, low, work)
    return [
        Page(number + 1, scanned.get(number, text), ocr=number in scanned)
        for number, text in enumerate(texts)
    ]


def _ocr_texts(
    pdf: Any, texts: list[str], low: list[int], work: Path
) -> dict[int, str]:
    """OCR text of the pages in `low` where it found more than the text layer has.

    `--skip-text` leaves out pages with any text at all, so a scan with a stamp ("Scanned with
    ...") is forced."""
    groups = {
        "--skip-text": [n for n in low if not texts[n]],
        "--force-ocr": [n for n in low if texts[n]],
    }
    found: dict[int, str] = {}
    for mode, numbers in groups.items():
        if not numbers:
            continue
        source, target = work / f"low{mode}.pdf", work / f"ocr{mode}.pdf"
        with pymupdf.open() as part:
            for number in numbers:
                part.insert_pdf(pdf, from_page=number, to_page=number)
            part.save(source)
        programs.ocr(source, target, mode, work)
        with _open_pdf(target) as result:
            for number, text in zip(numbers, _page_texts(result), strict=True):
                if len(text) > len(texts[number]):
                    found[number] = text
    return found
