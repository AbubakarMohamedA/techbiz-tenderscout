"""requirements_<ref>.xlsx: what the tender asks, where it says so, and how we stand (§13.6)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from tenderscout.catalogue.xlsx import add_row
from tenderscout.db.choices import REQUIREMENT_STAGES
from tenderscout.db.models import (
    EligibilityAssessment,
    Requirement,
    RequirementMatch,
    SourceCitation,
    Tender,
)
from tenderscout.facts.display import place
from tenderscout.packs.names import last_part
from tenderscout.packs.register import Register
from tenderscout.packs.summary import words

UNVERIFIED = "[UNVERIFIED SOURCE — CHECK]"  # §13.5
NOTHING_READ = "No requirements have been read yet."
NOT_ASSESSED = "Not assessed yet"
NOT_CLASSIFIED = "Not classified yet"  # the gap types of §11.5 are FR-034's
GAPS = frozenset({"PARTIAL", "NOT_MET", "UNKNOWN"})

# Column -> width.
COLUMNS = {
    "Stage": 20, "Lot": 8, "Code": 12, "Requirement": 70, "Citation": 45,
    "Exact words": 60, "Our status": 18, "Gap type": 20,
}  # fmt: skip


@dataclass(frozen=True)
class Line:
    """One requirement as the sheet and the e-mail (FR-032) show it."""

    stage: str
    lot: str
    code: str
    text: str
    citation: str
    quote: str  # the source's exact words
    status: str
    gap: str  # its gap type; empty: no gap
    explanation: str  # why we have that status


def requirement_lines(tender: Tender, register: Register) -> list[Line]:
    """By stage, then in the order they were read."""
    matches = newest_matches(tender)
    rows = tender.requirement_set.prefetch_related("sourcecitation_set__document")
    by_stage = sorted(
        rows.order_by("pk"), key=lambda r: REQUIREMENT_STAGES.index(r.stage)
    )
    return [_line(row, matches.get(row.pk), register) for row in by_stage]


def write_requirements(tender: Tender, register: Register, path: Path) -> None:
    book = Workbook()
    sheet = book.active
    assert isinstance(sheet, Worksheet)  # noqa: S101  (a new workbook has one sheet)
    sheet.title = "Requirements"
    add_row(sheet, list(COLUMNS), bold=True)
    sheet.freeze_panes = "A2"
    lines = requirement_lines(tender, register)
    for one in lines:
        add_row(sheet, [
            one.stage, one.lot, one.code, one.text, one.citation, one.quote, one.status,
            one.gap,
        ], wrap=True)  # fmt: skip
    if not lines:
        add_row(sheet, [NOTHING_READ])
    for number, width in enumerate(COLUMNS.values(), start=1):
        sheet.column_dimensions[get_column_letter(number)].width = width
    book.save(path)


def _line(row: Requirement, match: RequirementMatch | None, register: Register) -> Line:
    citation = next(iter(row.sourcecitation_set.all()), None)
    return Line(
        stage=words(row.stage),
        lot=row.lot_no or "",
        code=row.code or "",
        text=row.text,
        citation=_citation(row, citation, register),
        quote=(citation.snippet or "") if citation else "",
        status=words(match.status) if match and match.status else NOT_ASSESSED,
        gap=NOT_CLASSIFIED if match and match.status in GAPS else "",
        explanation=(match.explanation or "") if match else "",
    )


def newest_matches(tender: Tender) -> dict[int, RequirementMatch]:
    """By requirement, from the newest assessment."""
    newest = EligibilityAssessment.objects.filter(tender=tender).order_by("-id").first()
    if newest is None:
        return {}
    matches = RequirementMatch.objects.filter(assessment=newest)
    return {match.requirement_id: match for match in matches if match.requirement_id}


def _citation(
    requirement: Requirement, citation: SourceCitation | None, register: Register
) -> str:
    """TD-2 «RFP.pdf», p. 47, TR1 (§13.5)."""
    if citation is None:
        return UNVERIFIED
    document = citation.document
    entry = register.find(document.sha256)
    name = last_part(entry.name) if entry else document.title or "document"
    if entry and entry.label:
        source = f"{entry.label} «{name}»"
    else:
        source = f"«{name}» (no longer on the portal)"
    code = [requirement.code] if requirement.code else []
    text = ", ".join([source, *place(citation), *code])
    return text if citation.match != "NOT_FOUND" else f"{text} {UNVERIFIED}"
