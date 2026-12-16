"""Reads e-GP's Mark & Score workbook (ADR 0017): a summary sheet, then a sheet per form with one or more
tables. A table has a heading row (Marks, Score, Minimum Score, and the entity's own columns), a row
per criterion and a Total row. Column order differs, so columns are known by their headings."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from string import ascii_uppercase
from tempfile import TemporaryDirectory

from common.storage import object_store_from_settings
from tenderscout.db.models import Document
from tenderscout.documents.errors import DocumentError
from tenderscout.documents.forms import MARK_SCORE, Form, form_id, read_forms
from tenderscout.documents.process import audit_reading
from tenderscout.documents.text import CELL_SEPARATOR
from tenderscout.facts import Quote, SourceKind
from tenderscout.facts.scores import Basis
from tenderscout.scoring.store import save_tables
from tenderscout.scoring.tables import Criterion, PassMark, ScoringTable

type Row = Mapping[str, str]  # column -> text

_HEADINGS = ("MARKS", "SCORE", "MINIMUM SCORE")
_NUMBER_HEADING = re.compile(r"(S/?\s?NO?|SR\.?\s?NO|SERIAL NO)\.?", re.IGNORECASE)
_ANSWER_HEADING = re.compile(r"RESPONSE|REMARKS|IS DOCUMENT MANDATORY", re.IGNORECASE)
_ITEM_NUMBER = re.compile(r"(\d+(?:\.\d+)+)\s+")
# A quote stays inside one line of a chunk (600 characters), so it can be found there.
_MAX_QUOTE = 200


@dataclass
class _Block:
    """One table of a sheet."""

    sheet: str
    name: str
    columns: list[str]  # of marks, score and minimum
    heading: Row
    rows: list[Row] = field(default_factory=list)
    total: Row | None = None


def save_workbook(document_id: int) -> bool:
    """Save the tables of this document if it is a Mark & Score workbook of a tender; return whether
    they are the tender's tables now. It must have been processed, or its quotes are not found.

    A workbook that contradicts itself raises a DocumentError, which is audited."""
    document = Document.objects.get(pk=document_id)
    if document.form_id != MARK_SCORE or document.tender_id is None:
        return False
    data = object_store_from_settings().get(document.storage_key)
    with TemporaryDirectory(prefix="tenderscout-scores-") as folder:
        path = Path(folder) / "document"
        path.write_bytes(data)
        try:
            tables = read_tables(read_forms(path), document.pk)
        except DocumentError as error:
            audit_reading(document, outcome=type(error).__name__, reason=str(error))
            raise
    return bool(tables) and save_tables(
        document.tender_id, SourceKind.MARK_SCORE, tables
    )


def read_tables(forms: Sequence[Form], document_id: int) -> list[ScoringTable]:
    """The tables of all forms. Several are components: A, B, ... unless each has its own name."""
    blocks = [b for f in forms if not _is_summary(f) for b in _blocks(f)]
    names = [b.name for b in blocks]
    if len(set(names)) < len(names):
        names = list(ascii_uppercase[: len(names)])
    if len(names) < len(blocks):
        raise DocumentError("too many scoring tables")
    tables = [
        _table(block, name if len(blocks) > 1 else None, document_id)
        for block, name in zip(blocks, names, strict=True)
    ]
    for form in filter(_is_summary, forms):
        _check_summary(form, tables)
    return tables


def _is_summary(form: Form) -> bool:
    return form_id(form.title) == MARK_SCORE


def _blocks(form: Form) -> list[_Block]:
    blocks: list[_Block] = []
    current: _Block | None = None
    name = form.title or form.sheet
    for row in form.cells:
        first = next(iter(row.values()))
        columns = _columns(row)
        if columns:
            current = _Block(form.sheet, name.strip(), columns, row)
            blocks.append(current)
        elif current is None:
            name = first if len(row) == 1 else name
        elif first.upper() == "TOTAL":
            current.total, current = row, None
        else:
            current.rows.append(row)
    if current is not None:
        raise DocumentError("a scoring table has no total")
    return blocks


def _columns(row: Row) -> list[str] | None:
    """The columns of marks, score and minimum, if this is a heading row. The entity may have a
    column "Marks" too: e-GP's own come first."""
    found: dict[str, str] = {}
    for column, value in row.items():
        found.setdefault(value.upper(), column)
    if not all(heading in found for heading in _HEADINGS):
        return None
    return [found[heading] for heading in _HEADINGS]


def _table(block: _Block, component: str | None, document_id: int) -> ScoringTable:
    criteria = tuple(_criterion(block, row, document_id) for row in block.rows)
    total = block.total or {}
    marks, score, minimum = (_number(total, column) for column in block.columns)
    if not criteria or not marks or not score:
        raise DocumentError("a scoring table has no marks")
    if sum(c.max_marks or 0 for c in criteria) != marks:
        raise DocumentError("the marks of a scoring table do not add up")
    quote = _quote(block, total, document_id)
    try:
        return ScoringTable(
            criteria,
            component=component,
            marks_total=marks,
            score_total=score,
            pass_mark=PassMark(minimum, Basis.SCORE, quote) if minimum else None,
        )
    except ValueError as error:
        raise DocumentError(str(error)) from error


def _criterion(block: _Block, row: Row, document_id: int) -> Criterion:
    marks, _, minimum = (_number(row, column) for column in block.columns)
    code = None
    words: list[str] = []
    for column, heading in block.heading.items():
        value = row.get(column, "").strip()
        if column in block.columns or value in ("", "-"):
            continue
        if _NUMBER_HEADING.fullmatch(heading.strip()):
            code = value.rstrip(".")
        elif not _ANSWER_HEADING.search(heading) and not _is_number(value):
            words.append(value)
    for value in words:
        if item := _ITEM_NUMBER.match(value):
            code = item[1]  # "2.1 ARCHITECTURE" below the heading numbered 2
    if not words:
        raise DocumentError("a criterion has no words")
    return Criterion(
        " - ".join(words),
        _quote(block, row, document_id),
        code=code,
        max_marks=marks,
        min_score=minimum or None,
    )


def _quote(block: _Block, row: Row, document_id: int) -> Quote:
    text = CELL_SEPARATOR.join(row.values())
    if len(text) > _MAX_QUOTE:
        text = text[:_MAX_QUOTE].rsplit(" ", 1)[0]
    return Quote(document_id, text, sheet=block.sheet)


def _check_summary(form: Form, tables: Sequence[ScoringTable]) -> None:
    """The first sheet repeats the total of all forms."""
    columns = next((c for row in form.cells if (c := _columns(row))), None)
    total = next(
        (r for r in form.cells if next(iter(r.values())).upper() == "TOTAL"), None
    )
    if columns is None or total is None:
        return
    if _number(total, columns[0]) != sum(t.marks for t in tables):
        raise DocumentError("the scoring summary gives another total than its tables")


def _number(row: Row, column: str) -> Decimal | None:
    value = row.get(column)
    if value is None:
        return None
    try:
        number = Decimal(value.replace(",", ""))
    except InvalidOperation as error:
        raise DocumentError("marks that are no number") from error
    if not number.is_finite() or number < 0:
        raise DocumentError("marks that are no number")
    return number


def _is_number(value: str) -> bool:
    return re.fullmatch(r"\d+(\.\d+)?", value) is not None
