"""`Deadline_Board_<date>.xlsx` (§14.7): the board's tables, to sort and filter. Dates and scores are
real dates and numbers; everything else is text, so no title can be a formula."""

from __future__ import annotations

import datetime as dt
import io
from collections.abc import Iterable, Mapping, Sequence

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from tenderscout.board.read import Board
from tenderscout.board.rows import Row

MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
_DATE = "ddd dd mmm yyyy hh:mm"

type Value = str | int | dt.datetime | None

# Column -> width.
COLUMNS = {
    "#": 5, "Closes (EAT)": 22, "Time left": 14, "Band": 22, "Ref": 28, "Title": 50,
    "Procuring entity": 35, "Verdict": 20, "Score": 8, "Decision": 14, "Method": 18,
    "Clarification deadline": 26, "Tender security": 20, "How to submit": 30,
    "Next mandatory event": 35, "Lots": 35, "Our registration": 18, "Marks": 25,
    "Remarks": 60, "Link": 40, "Tender ID": 10,
}  # fmt: skip
BEST = {
    "Score": 8, "Remarks": 30, "Ref": 28, "Title": 50, "Closes (EAT)": 22, "Method": 18,
    "Decision": 14, "Tender ID": 10,
}  # fmt: skip


def board_workbook(board: Board) -> bytes:
    book = Workbook()
    sheet = book.active
    assert isinstance(sheet, Worksheet)  # noqa: S101  (a new workbook has one sheet)
    sheet.title = "Deadline Board"
    _fill(sheet, COLUMNS, [_cells(row) for row in (*board.rows, *board.skipped)])
    best = [
        [one.points, one.score, one.row.ref, one.row.title, _local(one.row.closing),
         one.row.method, one.row.decision, one.tender_id]
        for one in board.chances
    ]  # fmt: skip
    _fill(book.create_sheet("Best chances"), BEST, best)
    if board.calls:
        calls = [_cells(row) for row in board.calls]
        _fill(book.create_sheet("Registration calls"), COLUMNS, calls)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def _cells(row: Row) -> list[Value]:
    remarks = [
        f"Closing date was {row.was}" if row.was else "",
        "The sources disagree about the closing date: this is the earliest"
        if row.conflict
        else "",
        row.by_hand or "",
        *row.warnings,
    ]
    return [
        row.number, _local(row.closing), row.left, row.band, row.ref, row.title,
        row.entity, row.verdict, row.points, row.decision, row.method,
        row.clarification, row.security, row.submission, row.event, "\n".join(row.lots),
        row.registration, ", ".join(row.marks), "\n".join(filter(None, remarks)),
        "\n".join(link.url for link in row.links), row.tender_id,
    ]  # fmt: skip


def _local(at: dt.datetime | None) -> dt.datetime | None:
    """A sheet knows no time zones: the time in Nairobi."""
    return timezone.localtime(at).replace(tzinfo=None) if at else None


def _fill(
    sheet: Worksheet, columns: Mapping[str, int], rows: Iterable[Sequence[Value]]
) -> None:
    _add(sheet, list(columns))
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for row in rows:
        _add(sheet, row)
    for number, width in enumerate(columns.values(), start=1):
        sheet.column_dimensions[get_column_letter(number)].width = width
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions


def _add(sheet: Worksheet, values: Sequence[Value]) -> None:
    sheet.append(
        [ILLEGAL_CHARACTERS_RE.sub("", v) if isinstance(v, str) else v for v in values]
    )
    for cell in sheet[sheet.max_row]:
        if isinstance(cell.value, str):
            cell.data_type = "s"
        elif isinstance(cell.value, dt.datetime):
            cell.number_format = _DATE
        cell.alignment = Alignment(wrap_text=True, vertical="top")
