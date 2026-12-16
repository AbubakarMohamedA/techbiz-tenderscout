"""The command, the Excel file for management and the monthly job (§15.5)."""

from __future__ import annotations

from io import StringIO
from pathlib import Path

import openpyxl
import pytest
from django.core.management import CommandError, call_command

from tenderscout.catalogue import load_sample, refresh
from tenderscout.catalogue.xlsx import write_xlsx
from tenderscout.db.models import CatalogueVersion
from tenderscout.tasks import catalogue as catalogue_tasks
from tests.catalogue.tenders import learned
from tests.catalogue.test_catalogue import newest

pytestmark = [pytest.mark.fr("FR-024"), pytest.mark.django_db]

TAX = "Valid tax compliance certificate"


def _run(*args: str) -> str:
    out = StringIO()
    call_command("compliance_catalogue", *args, stdout=out)
    return out.getvalue()


def test_the_command_loads_shows_and_refreshes() -> None:
    assert "version 1: sample of 21 tenders" in _run("load")
    shown = _run("show", "--method", "RFQ", "--level", "FIRM")
    assert "No person has checked" in shown
    assert "1 of 1" in shown
    assert "[CR12]" not in shown  # the item; other items' words may name CR12
    learned(TAX)
    assert "version 2: 22 tenders" in _run("refresh")


def test_the_command_sets_a_lead_time() -> None:
    _run("load")
    _run("lead-time", "CR12", "2 days", "--by", "COMPLIANCE_OFFICER")
    assert "2 days" in _run("show")
    with pytest.raises(CommandError, match="NO_SUCH"):
        _run("lead-time", "NO_SUCH", "2 days", "--by", "COMPLIANCE_OFFICER")


def test_showing_before_loading_says_what_to_do() -> None:
    with pytest.raises(CommandError, match="load"):
        _run("show")


def test_the_excel_file_has_the_columns_of_the_blueprint(tmp_path: Path) -> None:
    _run("load")
    _run("export", str(tmp_path / "catalogue.xlsx"))
    book = openpyxl.load_workbook(tmp_path / "catalogue.xlsx")
    rows = [[c.value for c in row] for row in book["Catalogue"].iter_rows()]
    header = next(i for i, row in enumerate(rows) if row[0] == "Stage")
    top = " ".join(str(row[0]) for row in rows[:header])
    assert "sample of 21 tenders" in top
    assert "No person has checked" in top
    assert rows[header][:9] == [
        "Stage", "Level", "Item", "Frequency", "Typical wording/threshold",
        "Issuing body", "Usual lead time", "Our status", "Priority",
    ]  # fmt: skip
    assert len(rows) == header + 1 + 51
    tenders = [r[0].value for r in book["Sample tenders"].iter_rows(min_row=2)]
    assert tenders == [f"T{n:02}" for n in range(1, 22)]  # thresholds name them


def test_text_of_a_tender_never_becomes_a_formula(tmp_path: Path) -> None:
    learned(TAX, tender_ref="=1+1\x0b")
    refresh()
    write_xlsx(newest(), tmp_path / "c.xlsx")
    book = openpyxl.load_workbook(tmp_path / "c.xlsx")
    cells = [cell for sheet in book for row in sheet.iter_rows() for cell in row]
    assert any(str(cell.value).startswith("=1+1") for cell in cells)
    assert not [cell for cell in cells if cell.data_type == "f"]


def test_the_monthly_job_refreshes_the_catalogue() -> None:
    load_sample()
    learned(TAX)
    catalogue_tasks.refresh_catalogue.apply(throw=True)
    assert CatalogueVersion.objects.count() == 2
