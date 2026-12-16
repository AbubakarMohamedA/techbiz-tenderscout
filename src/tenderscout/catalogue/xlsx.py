"""The catalogue as an Excel file for management (§15.5). It shows our status: keep it private."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from tenderscout.catalogue.definitions import definitions
from tenderscout.catalogue.show import Catalogue

# Column -> width. The first nine are those of §15.5, in its order.
COLUMNS = {
    "Stage": 20, "Level": 12, "Item": 45, "Frequency": 18, "Typical wording/threshold": 55,
    "Issuing body": 30, "Usual lead time": 40, "Our status": 24, "Priority": 10,
    "Validity": 35, "By method": 40, "Kinds of entity": 40, "Seen in": 60, "Key": 35,
}  # fmt: skip


def write_xlsx(catalogue: Catalogue, path: Path) -> None:
    book = Workbook()
    sheet = book.active
    assert isinstance(sheet, Worksheet)  # noqa: S101  (a new workbook has one sheet)
    sheet.title = "Catalogue"
    for line in (catalogue.title, *catalogue.notes):
        add_row(sheet, [line])
    add_row(sheet, list(COLUMNS), bold=True)
    sheet.freeze_panes = f"A{sheet.max_row + 1}"  # `sheet.cell` would add a row
    for e in catalogue.entries():
        add_row(sheet, [
            e.stage, e.level, e.item, e.frequency, e.threshold, e.issuing_body, e.lead_time,
            e.status_text, e.priority, e.validity, e.by_method, e.entity_types,
            "\n".join(e.citations), e.key,
        ], wrap=True)  # fmt: skip
    for number, width in enumerate(COLUMNS.values(), start=1):
        sheet.column_dimensions[get_column_letter(number)].width = width
    _sample_sheet(book.create_sheet("Sample tenders"))
    book.save(path)


def _sample_sheet(sheet: Worksheet) -> None:
    """What T01 to T21 in the thresholds stand for."""
    add_row(sheet, ["Tender", "Reference", "Method", "Checked by a person"], bold=True)
    for tid, tender in definitions().tenders.items():
        checked = "yes" if tender.checked else "no"
        add_row(sheet, [tid, tender.reference, tender.method, checked])
    sheet.column_dimensions["B"].width = 32


def add_row(
    sheet: Worksheet, values: Sequence[str], *, bold: bool = False, wrap: bool = False
) -> None:
    """Every cell is text, so words of a tender that start with "=" are never a formula."""
    sheet.append([ILLEGAL_CHARACTERS_RE.sub("", value) for value in values])
    for cell in sheet[sheet.max_row]:
        cell.data_type = "s"
        cell.font = Font(bold=bold)
        if wrap:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
