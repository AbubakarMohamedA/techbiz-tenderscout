"""e-GP's form workbooks are read in full, and e-GP's own filled-in answers are set apart."""

from __future__ import annotations

from pathlib import Path

import openpyxl
import pytest

from tenderscout.documents import forms
from tenderscout.documents.errors import DocumentError
from tenderscout.documents.forms import Default, form_id, read_forms
from tests.documents.egp import (
    QUESTIONNAIRE,
    questionnaire,
    sheets,
    workbook,
    write_zip,
)

pytestmark = pytest.mark.fr("FR-071")


def _saved(folder: Path, data: bytes) -> Path:
    path = folder / "form.xlsx"
    path.write_bytes(data)
    return path


def test_a_sheet_that_declares_a1_as_its_size_is_read_in_full(tmp_path: Path) -> None:
    path = _saved(tmp_path, questionnaire())
    # Counted by hand, see QUESTIONNAIRE in egp.py.
    [form] = read_forms(path)
    assert form.last_row == 16
    assert len(form.rows) == 8
    assert form.title == QUESTIONNAIRE["B1"]
    assert form.rows[-1] == [QUESTIONNAIRE["B16"]]
    assert form.rows[3] == ["STATEMENT", "YEAR", "TENDERER'S RESPONSE"]


def test_answers_filled_in_by_egp_are_never_output(tmp_path: Path) -> None:
    [form] = read_forms(_saved(tmp_path, questionnaire()))
    cells = [cell for row in form.rows for cell in row]
    for value in ("YES", "PRIME CONTRACTOR", "PUBLIC", "20232025"):
        assert value not in cells
    # What was left out is known, so nothing is lost without a trace.
    assert form.defaults == [
        Default("C11", "20232025"),
        Default("D11", "YES"),
        Default("D12", "PRIME CONTRACTOR"),
        Default("D13", "PUBLIC"),
    ]
    assert "CONTRACT NON-PERFORMANCE OCCURRED\n" in form.text
    # The same words inside a sentence are the tender's own.
    assert "USE OF YES OR NO WITHOUT AN EXPLANATION" in form.text
    assert "PRIVATE OR PUBLIC" in form.text


def test_every_choice_of_a_drop_down_is_a_default(tmp_path: Path) -> None:
    data = workbook(
        {"B1": "FORM EQU- EQUIPMENT", "B10": "SOURCE", "B11": "OWNED", "B12": "KES"},
        {"B11": "OWNED,RENTED", "C12": "YES,NO"},
    )
    [form] = read_forms(_saved(tmp_path, data))
    assert form.defaults == [Default("B11", "OWNED")]
    assert form.rows == [["FORM EQU- EQUIPMENT"], ["SOURCE"], ["KES"]]


def test_the_known_defaults_are_left_out_without_a_drop_down_too(
    tmp_path: Path,
) -> None:
    data = workbook({"B1": "FORM", "B2": "yes ", "B3": "Prime Contractor"})
    [form] = read_forms(_saved(tmp_path, data))
    assert form.rows == [["FORM"]]
    assert [d.value for d in form.defaults] == ["yes", "Prime Contractor"]


def test_eight_digits_are_garbled_years_only_under_a_year_heading(
    tmp_path: Path,
) -> None:
    data = workbook(
        {
            "B1": "PRICE SCHEDULE",
            "B3": "ITEM CODE",
            "C3": "YEAR",
            "B4": "20122001",  # a product code, not 2012 to 2001
            "C4": 20242025,
            "B5": "20202021",
            "C5": "2023-2025",  # readable: the entity's own period
        }
    )
    [form] = read_forms(_saved(tmp_path, data))
    assert form.defaults == [Default("C4", "20242025")]
    assert form.rows[2:] == [["20122001"], ["20202021", "2023-2025"]]


def test_the_entitys_own_values_stay(tmp_path: Path) -> None:
    data = workbook({"B1": "PRICE SCHEDULE FORM", "B12": "2110150102", "F12": "1"})
    [form] = read_forms(_saved(tmp_path, data))
    assert form.text == "PRICE SCHEDULE FORM\n2110150102 | 1"


def test_each_sheet_is_a_form_of_its_own(tmp_path: Path) -> None:
    data = sheets({"Sheet0": {"B1": "Mark & Score"}, "TECH": {"A1": "no title"}})
    found = read_forms(_saved(tmp_path, data))
    assert [(f.sheet, f.title) for f in found] == [
        ("Sheet0", "Mark & Score"),
        ("TECH", None),
    ]


def test_a_title_is_one_clean_line(tmp_path: Path) -> None:
    data = workbook({"B1": "8 \tFORM CCC-1\n SUMMARY  SHEET "})
    assert read_forms(_saved(tmp_path, data))[0].title == "8 FORM CCC-1 SUMMARY SHEET"


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("FORM OF TENDER", "FORM_OF_TENDER"),
        ("TENDERER’S INFORMATION AND CONFIDENTIAL BUSINESS QUESTIONNAIRE", "CBQ"),
        ("FORM CON – 2- HISTORICAL CONTRACT NON-PERFORMANCE, PENDING LITI", "CON_2"),
        ("8 FORM CCC-1 SUMMARY SHEET- CURRENT CONTRACT COMMITMENTS", "CCC"),
        ("COUNTRY OF ORIGIN CODE TABLE", "COUNTRY_ORIGIN"),
        ("FOREIGN TENDERERS 40 PERCENT RULE", "FOREIGN_40"),
        ("LIST OF PROPOSED SUBCONTRACTORS", "SUBCONTRACTORS"),
        ("INTELLECTUAL PROPERTY FORMS", "IP_SOFTWARE"),
        ("FORM FIN – 3 1- FINANCIAL SITUATION AND PERFORMANCE", "FIN_SITUATION"),
        ("FORM FIN –2 AVERAGE ANNUAL TURNOVER", "FIN_TURNOVER"),
        ("FORM F-3 FINANCIAL RESOURCES", "FIN_RESOURCES"),
        ("FORM EXP - 1 EXPERIENCE – GENERAL EXPERIENCE", "EXP_GENERAL"),
        ("FORM EXP -4 2(A)- SPECIFIC CONTRACT MANAGEMENT EXPERIENCE", "EXP_SPECIFIC"),
        ("FORM EXP-4 2(B)- EXPERIENCE IN KEY ACTIVITIES", "EXP_SPECIFIC"),
        ("FORM PER-1- CONTRACTORS' REPRESENTATIVE AND KEY PERSONNEL", "PERSONNEL"),
        ("DECLARATION FOR FORM PER -2", "CV"),
        ("FORM EQU- EQUIPMENT", "EQU"),
        ("THE SPECIFICATIONS AND PRICED ACTIVITY SCHEDULES", "PRICE"),
        ("TECHNICAL TENDER EVALUATION FORM", "TECH_EVAL"),
        ("Mark & Score", "MARK_SCORE"),
        ("SCHEDULE OF REQUIREMENT FORM", None),
        (None, None),
    ],
)
def test_a_form_is_identified_by_its_title(
    title: str | None, expected: str | None
) -> None:
    assert form_id(title) == expected


def test_a_damaged_workbook_is_an_error_of_the_file(tmp_path: Path) -> None:
    with pytest.raises(DocumentError):
        read_forms(_saved(tmp_path, b"PK\x03\x04 not a workbook"))


def test_a_zip_that_is_no_workbook_is_an_error_of_the_file(tmp_path: Path) -> None:
    path = write_zip(tmp_path / "form.xlsx", {"notes.txt": b"x"})
    with pytest.raises(DocumentError, match="damaged"):
        read_forms(path)


def test_a_lone_cell_far_away_does_not_fill_the_memory(tmp_path: Path) -> None:
    book = openpyxl.Workbook()
    book.worksheets[0]["XFD1048576"] = "x"
    path = tmp_path / "far.xlsx"
    book.save(path)
    with pytest.raises(DocumentError, match="too large"):
        read_forms(path)


def test_a_workbook_that_unpacks_to_too_much_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(forms, "MAX_UNPACKED", 1_000)
    with pytest.raises(DocumentError, match="larger than"):
        read_forms(_saved(tmp_path, questionnaire()))
