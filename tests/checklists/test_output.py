"""Method_Checklists.xlsx, the command and the monthly job (§15.10.1)."""

from __future__ import annotations

from io import StringIO
from pathlib import Path

import openpyxl
import pytest
from django.core.management import CommandError, call_command

from tenderscout.checklists import latest, load_sample
from tenderscout.checklists.xlsx import write_xlsx
from tenderscout.db.models import MethodChecklistItem
from tenderscout.tasks import catalogue as catalogue_tasks
from tests.catalogue.tenders import learned

pytestmark = [pytest.mark.fr("FR-025"), pytest.mark.django_db]


def _run(*args: str) -> str:
    out = StringIO()
    call_command("method_checklists", *args, stdout=out)
    return out.getvalue()


def test_method_checklists_xlsx_has_one_sheet_per_method(tmp_path: Path) -> None:
    load_sample()
    path = tmp_path / "Method_Checklists.xlsx"
    write_xlsx(path)
    book = openpyxl.load_workbook(path)
    assert book.sheetnames == ["OPEN", "EOI", "RFP", "RFQ", "FRAMEWORK"]
    sheet = book["OPEN"]
    rows = [[str(c.value or "") for c in row] for row in sheet.iter_rows()]
    assert rows[0][0] == "OPEN checklist, version 1: 11 tenders (sample of 21 tenders)"
    assert any("No person has checked" in row[0] for row in rows)
    header = rows.index(next(r for r in rows if r[0] == "Tier"))
    assert rows[header][:6] == ["Tier", "Item", "Question (true or false)", "Stage",
                                "Level", "How often"]  # fmt: skip
    body = rows[header + 1 :]
    expected = MethodChecklistItem.objects.filter(method="OPEN", version=1).count()
    assert len(body) == expected
    assert [r[0] for r in body] == sorted(
        (r[0] for r in body), key=["Core", "Common"].index
    )
    tax = next(r for r in body if r[-1] == "TAX_COMPLIANCE")
    assert tax[5] == "11 of 11"


def test_tender_words_never_become_formulas(tmp_path: Path) -> None:
    load_sample()
    MethodChecklistItem.objects.filter(method="RFQ", item_key="TAX_COMPLIANCE").update(
        standard_wording="=HYPERLINK(1)"
    )
    write_xlsx(tmp_path / "x.xlsx")
    sheet = openpyxl.load_workbook(tmp_path / "x.xlsx")["RFQ"]
    cell = next(
        c for row in sheet.iter_rows() for c in row if c.value == "=HYPERLINK(1)"
    )
    assert cell.data_type == "s"


def test_the_command_loads_shows_rebuilds_and_exports(tmp_path: Path) -> None:
    assert "OPEN checklist, version 1" in _run("load")
    shown = _run("show", "RFQ")
    assert "RFQ checklist, version 1" in shown
    assert "Only 1 tender" in shown
    assert "[TAX_COMPLIANCE]" in shown
    assert "[TAX_COMPLIANCE]" in _run("show")  # every method
    learned("Valid tax compliance certificate")
    assert "OPEN checklist, version 2" in _run("rebuild")
    target = tmp_path / "out.xlsx"
    assert str(target) in _run("export", str(target))
    assert target.exists()


def test_the_command_refuses_what_it_cannot_do() -> None:
    with pytest.raises(CommandError, match="load"):
        _run("show")
    _run("load")
    with pytest.raises(CommandError, match="DIRECT"):
        _run("show", "DIRECT")


def test_the_monthly_catalogue_job_rebuilds_the_checklists() -> None:
    load_sample()
    learned("Valid tax compliance certificate")
    catalogue_tasks.refresh_catalogue()
    assert latest("OPEN").version == 2  # type: ignore[union-attr]
