"""What the parser process answers, run in this process so that each branch is measured (the child
processes of the other tests are not). Small made-up files only: no OCR, no LibreOffice."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import openpyxl
import pymupdf
import pytest

from tenderscout.documents.programs import ProgramMissing
from tenderscout.parser import wire, work
from tests.security.evil import make_zip

pytestmark = pytest.mark.fr("FR-048")


def _pdf() -> bytes:
    pdf = pymupdf.open()
    pdf.new_page().insert_text(
        (72, 72), "Invitation to tender for a records system, number 7."
    )
    return bytes(pdf.tobytes())


def _xlsx() -> bytes:
    book = openpyxl.Workbook()
    sheet = book.worksheets[0]
    sheet.title = "Prices"
    sheet["A1"] = "Item"
    data = io.BytesIO()
    book.save(data)
    return data.getvalue()


def _answer(
    tmp_path: Path, task: str, data: bytes, **options: Any
) -> tuple[Any, bytes]:
    request, answer = tmp_path / "request", tmp_path / "answer"
    with request.open("wb") as file:
        wire.write_head(file, {"task": task, "options": options})
        file.write(data)
    work.answer_file(request, answer, tmp_path)
    with answer.open("rb") as file:
        return wire.read_head(file), file.read()


def test_the_text_of_a_pdf(tmp_path: Path) -> None:
    head, _ = _answer(tmp_path, "read", _pdf(), as_forms=False)
    assert "records system" in head["result"]["pages"][0]["text"]


def test_e_gp_forms_are_read_sheet_by_sheet(tmp_path: Path) -> None:
    head, _ = _answer(tmp_path, "read", _xlsx(), as_forms=True)
    [page] = head["result"]["pages"]
    assert page["title"] == "Prices"
    head, _ = _answer(tmp_path, "forms", _xlsx())
    assert [form["sheet"] for form in head["result"]] == ["Prices"]


def test_a_zip_is_unpacked_and_its_bytes_follow(tmp_path: Path) -> None:
    data = make_zip(("one.txt", b"first"), ("two.txt", b"second"))
    head, rest = _answer(tmp_path, "pack", data)
    assert [file["size"] for file in head["result"]["files"]] == [5, 6]
    assert rest == b"firstsecond"


def test_what_is_in_a_zip(tmp_path: Path) -> None:
    head, _ = _answer(tmp_path, "contents", make_zip(("one.txt", b"first")))
    [listed] = head["result"]
    assert (listed["name"], listed["size"]) == ("one.txt", 5)
    head, _ = _answer(tmp_path, "contents", _pdf())
    assert head == {"result": None}


def test_a_file_it_cannot_read_is_named_not_raised(tmp_path: Path) -> None:
    head, _ = _answer(tmp_path, "read", b"hello", as_forms=False)
    assert head["error"] == "UnsupportedDocument"


def test_a_missing_program_is_said_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def missing(*_: Any) -> None:
        raise ProgramMissing("tesseract is not installed on this machine")

    monkeypatch.setattr(work, "read_document", missing)
    head, _ = _answer(tmp_path, "read", _pdf(), as_forms=False)
    assert head == {"missing": "tesseract is not installed on this machine"}


def test_main_works_in_the_folder_it_is_started_in(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    request, answer = tmp_path / "request", tmp_path / "answer"
    with request.open("wb") as file:
        wire.write_head(file, {"task": "contents", "options": {}})
        file.write(_pdf())
    monkeypatch.chdir(tmp_path)
    work.main(str(request), str(answer))
    with answer.open("rb") as file:
        assert wire.read_head(file) == {"result": None}
