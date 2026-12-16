"""e-GP's form workbooks (FR-071, ADR 0015): their titles, and what they say and ask.

e-GP cuts file names, so a form is known by its title in cell B1. It also fills in the first choice
of every drop-down (`YES`, `PRIME CONTRACTOR`, `PUBLIC`) and joins years (`20232025`). Those are
nobody's answers: they are kept apart as `defaults` and never appear in the rows or the text.
"""

from __future__ import annotations

import re
import warnings
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import openpyxl

from tenderscout.documents.archive import check_size
from tenderscout.documents.errors import DocumentError
from tenderscout.documents.text import CELL_SEPARATOR, clean

# Real forms unpack to less than 200 KB and have a few hundred cells.
MAX_UNPACKED = 20 * 1024 * 1024
MAX_CELLS = 200_000
_FILLED_IN = {"YES", "PRIME CONTRACTOR", "PUBLIC"}
_GARBLED_YEARS = re.compile(r"(?:19|20)\d\d(?:19|20)\d\d")
_DASHES = re.compile(r"[‐-―−]")

# Form names of the forms catalogue, by words of the title; the first match counts.
_FORM_IDS = [
    (name, re.compile(pattern))
    for name, pattern in (
        ("MARK_SCORE", r"^MARK & SCORE$"),
        ("FORM_OF_TENDER", r"^FORM OF TENDER$"),
        ("CBQ", r"CONFIDENTIAL BUSINESS QUESTIONNAIRE"),
        ("CON_2", r"NON-PERFORMANCE"),
        ("CCC", r"CONTRACT COMMITMENTS"),
        ("COUNTRY_ORIGIN", r"COUNTRY OF ORIGIN"),
        ("FOREIGN_40", r"FOREIGN TENDERERS 40"),
        ("SUBCONTRACTORS", r"SUBCONTRACTORS"),
        ("IP_SOFTWARE", r"INTELLECTUAL PROPERTY"),
        ("FIN_TURNOVER", r"ANNUAL TURNOVER"),
        ("FIN_RESOURCES", r"FINANCIAL RESOURCES"),
        ("FIN_SITUATION", r"FINANCIAL SITUATION"),
        ("EXP_GENERAL", r"GENERAL EXPERIENCE"),
        ("EXP_SPECIFIC", r"SPECIFIC .*EXPERIENCE|EXPERIENCE IN KEY ACTIVITIES"),
        ("CV", r"FORM PER ?- ?2"),
        ("PERSONNEL", r"\bPERSONNEL\b"),
        ("EQU", r"\bEQUIPMENT\b"),
        ("PRICE", r"PRICE SCHEDULE|PRICED ACTIVITY"),
        ("TECH_EVAL", r"\bTECHNICAL\b.*\bEVALUATION\b"),
    )
]
MARK_SCORE = "MARK_SCORE"


@dataclass(frozen=True)
class Default:
    """A value e-GP filled in, and where."""

    cell: str
    value: str


@dataclass(frozen=True)
class Form:
    sheet: str
    title: str | None  # cell B1
    last_row: int
    cells: list[dict[str, str]]  # column -> text, for each row that has any text
    defaults: list[Default]

    @property
    def rows(self) -> list[list[str]]:
        return [list(row.values()) for row in self.cells]

    @property
    def text(self) -> str:
        return clean("\n".join(CELL_SEPARATOR.join(row) for row in self.rows))


def form_id(title: str | None) -> str | None:
    """The catalogue's name for a form with this title, or None."""
    words = _DASHES.sub("-", title or "").upper()
    return next((name for name, rule in _FORM_IDS if rule.search(words)), None)


def read_forms(path: Path) -> list[Form]:
    """Every sheet of the workbook. The size a sheet declares (always `A1`) is ignored."""
    check_size(path, MAX_UNPACKED)
    try:
        # An open file, not the path: openpyxl refuses the names `unpack` gives, without extension.
        with path.open("rb") as file, warnings.catch_warnings():
            warnings.simplefilter("ignore")  # e-GP's workbooks have no default style
            # Not read as a stream: that mode does not give the drop-downs.
            with closing(openpyxl.load_workbook(file, data_only=True)) as book:
                return [_form(sheet) for sheet in book.worksheets]
    except DocumentError:
        raise
    except Exception as error:  # openpyxl lets many kinds through for a damaged file
        raise DocumentError("the workbook is damaged") from error


def _form(sheet: Any) -> Form:
    if sheet.max_row * sheet.max_column > MAX_CELLS:
        raise DocumentError("a sheet is too large for a form")
    drop_downs = [
        rule.sqref
        for rule in sheet.data_validations.dataValidation
        if rule.type == "list"
    ]
    rows: list[dict[str, str]] = []
    defaults: list[Default] = []
    year_columns: set[int] = set()
    for cells in sheet.iter_rows():
        row: dict[str, str] = {}
        for cell in cells:
            value = _text(cell.value)
            if not value:
                continue
            chosen = any(cell.coordinate in cells_ for cells_ in drop_downs)
            garbled = cell.column in year_columns and _GARBLED_YEARS.fullmatch(value)
            if chosen or garbled or value.upper() in _FILLED_IN:
                defaults.append(Default(cell.coordinate, value))
                continue
            if "YEAR" in value.upper():
                year_columns.add(cell.column)
            row[cell.column_letter] = value
        if row:
            rows.append(row)
    title = _text(sheet["B1"].value) or None
    return Form(sheet.title, title, sheet.max_row, rows, defaults)


def _text(value: object) -> str:
    return "" if value is None else clean(" ".join(str(value).split()))
