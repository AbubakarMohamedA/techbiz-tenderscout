"""Method_Checklists.xlsx: one sheet per method (§15.10.1). It shows no answers of ours."""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.utils import get_column_letter

from tenderscout.catalogue.xlsx import add_row
from tenderscout.checklists.show import every_latest

# Column -> width.
COLUMNS = {
    "Tier": 9, "Item": 45, "Question (true or false)": 55, "Stage": 20, "Level": 12,
    "How often": 16, "Usual threshold": 55, "Examples": 60, "Key": 35,
}  # fmt: skip


def write_xlsx(path: Path) -> None:
    book = Workbook()
    book.remove(book.active)  # type: ignore[arg-type]
    for checklist in every_latest():
        sheet = book.create_sheet(checklist.method)
        for line in (checklist.title, *checklist.notes):
            add_row(sheet, [line])
        add_row(sheet, list(COLUMNS), bold=True)
        sheet.freeze_panes = f"A{sheet.max_row + 1}"
        for e in checklist.entries():
            add_row(sheet, [
                e.tier.title(), e.item, e.question, e.stage, e.level, e.frequency,
                e.threshold, "\n".join(e.examples), e.key,
            ], wrap=True)  # fmt: skip
        for number, width in enumerate(COLUMNS.values(), start=1):
            sheet.column_dimensions[get_column_letter(number)].width = width
    book.save(path)
