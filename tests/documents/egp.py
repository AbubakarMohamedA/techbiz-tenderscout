"""Small e-GP packs made for a test, with the layout and the quirks of the real ones: folder names,
cut file names, sheets that declare `A1` as their size, and answers filled in by e-GP.

The wording is our own. Real packs are third-party documents and never enter Git."""

from __future__ import annotations

import io
import re
import zipfile
from collections.abc import Mapping
from pathlib import Path

import openpyxl
from openpyxl.worksheet.datavalidation import DataValidation

from tests.documents.pdfs import text_pdf

FORMS = "Bidding Form/Non-Financial For.../"
PRICES = "Bidding Form/Financial/"
SCORES = "Evaluation and Qualification/Mark & Score.xlsx"
BY_PE = "Document by PE/"
BY_PPRA = "Document Upload By PPRA/"
TOR = "Schedule of Requirement/Document by PE/"
MANDATORY = "Mandatory Evaluation Requirements/"
MAIN = "40001-SUPPLY OF A RECORDS SYSTEM.pdf"
FOOTER = (
    "This document has been generated electronically from the eGP Kenya portal "
    "(egpkenya.go.ke)     Page {} of {}"
)
IS_SCOPE = "FOR THE SUPPLY AND INSTALLATION OF THE INFORMATION SYSTEM AS SPECIFIED"

type Cells = Mapping[str, str | float]


def workbook(cells: Cells, lists: Mapping[str, str] | None = None) -> bytes:
    """One sheet, `Form`. `lists` gives cells a drop-down: {"C32": "YES,NO"}."""
    return sheets({"Form": cells}, lists)


def sheets(
    content: Mapping[str, Cells], lists: Mapping[str, str] | None = None
) -> bytes:
    book = openpyxl.Workbook()
    book.remove(book.worksheets[0])
    for name, cells in content.items():
        sheet = book.create_sheet(name)
        for cell, value in cells.items():
            sheet[cell] = value
        for cell, options in (lists or {}).items():
            rule = DataValidation(type="list", formula1=f'"{options}"')
            sheet.add_data_validation(rule)
            rule.add(cell)
    data = io.BytesIO()
    book.save(data)
    return _declare_a1(data.getvalue())


def _declare_a1(data: bytes) -> bytes:
    """What e-GP writes: `<dimension ref="A1"/>` whatever the sheet holds."""
    out = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(data)) as old,
        zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as new,
    ):
        for info in old.infolist():
            part = old.read(info)
            if info.filename.startswith("xl/worksheets/"):
                part, found = re.subn(
                    rb'<dimension ref="[^"]*"', b'<dimension ref="A1"', part
                )
                assert found == 1
            new.writestr(info.filename, part)
    return out.getvalue()


# Counted by hand in this dictionary: the last row is 16, and 8 rows hold text (1, 2, 6, 10, 11, 12,
# 13, 16). Row 4 holds an empty text, as e-GP writes, and the rows between are not there at all.
QUESTIONNAIRE: Cells = {
    "B1": "FORM CON-1 TENDERER’S ELIGIBILITY & CONFIDENTIAL BUSINESS QUESTIONNAIRE FORM",
    "B2": "Technical Evaluation Process : No",
    "B4": "",
    "B6": "STATE WHETHER THE COMPANY IS PRIVATE OR PUBLIC",
    "B10": "STATEMENT",
    "C10": "YEAR",
    "D10": "TENDERER'S RESPONSE",
    "B11": "CONTRACT NON-PERFORMANCE OCCURRED",
    "C11": "20232025",
    "D11": "YES",
    "B12": "ROLE IN THE CONTRACT",
    "D12": "PRIME CONTRACTOR",
    "B13": "KIND OF COMPANY",
    "D13": "PUBLIC",
    "B16": "USE OF YES OR NO WITHOUT AN EXPLANATION IS NOT RESPONSIVE",
}
DROP_DOWNS = {
    "D11": "YES,NO",
    "D12": "PRIME CONTRACTOR,JV MEMBER",
    "D13": "PUBLIC,PRIVATE",
}


def questionnaire() -> bytes:
    return workbook(QUESTIONNAIRE, DROP_DOWNS)


def main_pdf(folder: Path, scope: str = IS_SCOPE) -> bytes:
    """What e-GP generates: a cover, the instructions, and its footer on every page."""
    pages = [
        ["EXAMPLE AUTHORITY", "TENDER NAME: SUPPLY OF A RECORDS SYSTEM"],
        ["SECTION I - INSTRUCTIONS TO TENDERERS", "1.1 THIS TENDER IS", scope],
        ["3. FRAUD AND CORRUPTION", "3.1 THE PROCURING ENTITY REQUIRES COMPLIANCE"],
    ]
    numbered = [[*p, FOOTER.format(i, len(pages))] for i, p in enumerate(pages, 1)]
    return text_pdf(folder / "main.pdf", numbered).read_bytes()


def pack_files(folder: Path, *, scored: bool = True) -> dict[str, bytes]:
    """A whole pack, by path."""
    notice = text_pdf(folder / "notice.pdf", [["INVITATION TO TENDER"]]).read_bytes()
    tor = text_pdf(folder / "tor.pdf", [["TERMS OF REFERENCE"]]).read_bytes()
    docx = (
        Path(__file__).parents[1] / "fixtures/documents/invitation.docx"
    ).read_bytes()
    files = {
        MAIN: main_pdf(folder),
        FORMS + "40001_8 \tFORM CCC-....xlsx": workbook(
            {"B1": "8 \tFORM CCC-1 SUMMARY SHEET- CURRENT CONTRACT COMMITMENTS"}
        ),
        FORMS + "40001_FORM CON-1 T....xlsx": questionnaire(),
        FORMS + "40001_FORM FIN – 1....xlsx": workbook(
            {"B1": "FORM FIN – 1 FINANCIAL SITUATION"}
        ),
        PRICES + "40001_PRICE SCHEDU....xlsx": workbook({"B1": "PRICE SCHEDULE FORM"}),
        TOR + "TOR for the recor....pdf": tor,
        BY_PE + "INVITATION TO TENDER - RECORDS.pdf": notice,
        BY_PPRA + "Annex 1.docx": docx,
        BY_PPRA + "Annex 1_1.docx": docx,  # the same bytes twice, as in 10 real packs
    }
    if scored:
        files[SCORES] = sheets(
            {"Sheet0": {"B1": "Mark & Score"}, "TECH": {"B1": "TECHNICAL EVALUATION"}}
        )
    return files


def write_zip(path: Path, files: Mapping[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as out:
        for name, data in files.items():
            out.writestr(name, data)
    return path


def make_pack(folder: Path, *, scored: bool = True) -> Path:
    return write_zip(folder / "pack.zip", pack_files(folder, scored=scored))
