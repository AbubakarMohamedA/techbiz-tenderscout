"""Type detection, conversion and text per page, with the real LibreOffice and OCR programs."""

from __future__ import annotations

import os
import shutil
import socket
import sys
import time
import warnings
import zipfile
from pathlib import Path
from typing import Any

import openpyxl
import pymupdf
import pytest

from tenderscout.documents import programs
from tenderscout.documents.archive import unpack
from tenderscout.documents.errors import (
    ArchiveRefused,
    ConversionFailed,
    DocumentError,
    UnsupportedDocument,
)
from tenderscout.documents.filetype import FileType, detect
from tenderscout.documents.text import read_document
from tests.documents.pdfs import mixed_pdf, text_pdf

pytestmark = pytest.mark.fr("FR-019")

AES_256 = 5  # pymupdf.PDF_ENCRYPT_AES_256, which its type information leaves out
FIXTURES = Path(__file__).parents[1] / "fixtures/documents"


def _workbook(path: Path) -> Path:
    book = openpyxl.Workbook()
    sheet = book.worksheets[0]
    sheet.title = "Price Schedule"
    sheet.append(["Item", "Quantity"])
    sheet.append(["Licences", 25])
    book.create_sheet("Delivery")["C3"] = "Within 30 days"
    book.save(path)
    return path


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("invitation.doc", FileType.DOC),
        ("invitation.rtf", FileType.RTF),
        ("invitation.docx", FileType.DOCX),
        ("prices.xls", FileType.XLS),
    ],
)
def test_the_type_comes_from_the_bytes_not_the_extension(
    tmp_path: Path, name: str, expected: FileType
) -> None:
    disguised = tmp_path / "file.pdf"
    shutil.copy(FIXTURES / name, disguised)
    assert detect(disguised) is expected


def test_pdf_xlsx_and_zip_are_told_apart(tmp_path: Path) -> None:
    assert detect(text_pdf(tmp_path / "a.doc", [["x"]])) is FileType.PDF
    assert detect(_workbook(tmp_path / "b.xlsx")) is FileType.XLSX
    with zipfile.ZipFile(tmp_path / "c.zip", "w") as out:
        out.writestr("word/document.xml", "a zip that is not a Word file")
    assert detect(tmp_path / "c.zip") is FileType.ZIP


@pytest.mark.parametrize("data", [b"", b"MZ\x90\x00", b"Rar!\x1a\x07\x00", b"hello"])
def test_other_types_are_refused(tmp_path: Path, data: bytes) -> None:
    path = tmp_path / "tender.pdf"
    path.write_bytes(data)
    with pytest.raises(UnsupportedDocument):
        detect(path)


def test_a_doc_is_converted_and_read_by_page(tmp_path: Path) -> None:
    content = read_document(FIXTURES / "invitation.doc", tmp_path)
    assert content.file_type is FileType.DOC
    assert [p.number for p in content.pages] == [1, 2]
    assert "close on 14 January 2027 at 10:00 hours" in content.pages[0].text
    assert "valid tax compliance certificate" in content.pages[1].text
    assert not content.ocr_used


@pytest.mark.parametrize("name", ["invitation.rtf", "invitation.docx"])
def test_rtf_and_docx_are_read_by_page(tmp_path: Path, name: str) -> None:
    content = read_document(FIXTURES / name, tmp_path)
    assert "records management system" in content.pages[0].text
    assert "valid tax compliance certificate" in content.pages[1].text


def test_an_xls_is_converted_and_read_by_sheet(tmp_path: Path) -> None:
    content = read_document(FIXTURES / "prices.xls", tmp_path)
    assert content.file_type is FileType.XLS
    assert [(p.number, p.title) for p in content.pages] == [
        (1, "Price Schedule"),
        (2, "Delivery"),
    ]
    assert content.pages[0].text == "Item | Quantity\nLicences | 25"
    assert content.pages[1].text == "Within 30 days"


def test_an_xlsx_is_read_without_conversion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(programs, "run", pytest.fail)
    book = _workbook(tmp_path / "b.xlsx")
    assert read_document(book, tmp_path).pages[0].text.endswith("Licences | 25")


def test_a_cell_in_the_last_row_and_column_does_not_stall(tmp_path: Path) -> None:
    book = openpyxl.Workbook()
    book.worksheets[0]["XFD1048576"] = "far away"
    book.save(tmp_path / "far.xlsx")
    started = time.monotonic()
    assert read_document(tmp_path / "far.xlsx", tmp_path).pages[0].text == "far away"
    assert time.monotonic() - started < 20


def test_a_scanned_page_triggers_ocr_and_is_recorded(tmp_path: Path) -> None:
    content = read_document(mixed_pdf(tmp_path / "scan.pdf"), tmp_path)
    assert [p.ocr for p in content.pages] == [False, True]
    assert content.ocr_used
    assert "valid tax compliance certificate" in content.pages[1].text
    assert "text layer of its own" in content.pages[0].text


def test_a_scan_with_a_short_stamp_is_still_read(tmp_path: Path) -> None:
    source = mixed_pdf(tmp_path / "scan.pdf", stamp="Scanned with CamScanner")
    content = read_document(source, tmp_path)
    assert content.ocr_used
    assert "valid tax compliance certificate" in content.pages[1].text


def test_a_blank_page_is_not_recorded_as_ocr(tmp_path: Path) -> None:
    content = read_document(text_pdf(tmp_path / "blank.pdf", [[]]), tmp_path)
    assert [(p.number, p.text) for p in content.pages] == [(1, "")]
    assert not content.ocr_used


def test_a_text_page_of_50_characters_needs_no_ocr(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(programs, "run", pytest.fail)
    source = text_pdf(tmp_path / "t.pdf", [["x" * 50]])
    assert read_document(source, tmp_path).pages[0].text == "x" * 50


def test_a_pdf_with_a_password_is_refused(tmp_path: Path) -> None:
    source = tmp_path / "locked.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.save(source, encryption=AES_256, user_pw="fake")
    with pytest.raises(UnsupportedDocument, match="password"):
        read_document(source, tmp_path)


@pytest.mark.parametrize(
    "data",
    [b"%PDF-1.7 nothing", b"PK\x03\x04zz", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1zz"],
    ids=["pdf", "zip", "ole"],
)
def test_damaged_files_are_document_errors(tmp_path: Path, data: bytes) -> None:
    path = tmp_path / "damaged"
    path.write_bytes(data)
    with pytest.raises(DocumentError):
        read_document(path, tmp_path)


def test_a_zip_is_not_read_as_a_document(tmp_path: Path) -> None:
    with zipfile.ZipFile(tmp_path / "c.zip", "w") as out:
        out.writestr("a.txt", "x")
    with pytest.raises(UnsupportedDocument, match="unpack"):
        read_document(tmp_path / "c.zip", tmp_path)


def test_an_office_file_that_is_a_bomb_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tenderscout.documents import archive

    monkeypatch.setattr(archive, "MAX_BYTES", 1_000)
    with pytest.raises(ArchiveRefused, match="larger than"):
        read_document(_workbook(tmp_path / "b.xlsx"), tmp_path)


def test_nothing_inside_an_archive_is_executed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Planted programs with the names the bot uses are never started, whatever the folder."""
    marker, folder = tmp_path / "ran", tmp_path / "unpacked"
    folder.mkdir()
    script = f"#!/bin/sh\ntouch {marker}\n"
    with zipfile.ZipFile(tmp_path / "pack.zip", "w") as out:
        for name in ("run.sh", "soffice", "tesseract", "gs"):
            out.writestr(name, script)
        for name in ("ocrmypdf.py", "sitecustomize.py", "pikepdf.py"):
            out.writestr(name, f"open({str(marker)!r}, 'w')")
        out.write(FIXTURES / "invitation.doc", "notice.doc")
        out.write(mixed_pdf(tmp_path / "scan.pdf"), "scan.pdf")
    members = unpack(tmp_path / "pack.zip", folder)
    for member in members:  # even under their own names, next to the documents
        shutil.copy(member.path, folder / member.name)
        (folder / member.name).chmod(0o755)
    monkeypatch.chdir(folder)
    assert read_document(folder / "notice.doc", folder).pages
    assert read_document(folder / "scan.pdf", folder).ocr_used
    assert not marker.exists()


def test_programs_get_no_secrets_and_are_stopped_in_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("S3_SECRET_KEY", "fake-secret")
    show = "import os,sys; open(sys.argv[1], 'w').write(repr(dict(os.environ)))"
    seen = tmp_path / "env.txt"
    programs.run([sys.executable, "-c", show, str(seen)], tmp_path, timeout_s=30)
    assert "fake-secret" not in seen.read_text()
    assert str(tmp_path) in seen.read_text()  # HOME: no profile of the real user

    pid = tmp_path / "pid"
    child = f"import os,time; open({str(pid)!r},'w').write(str(os.getpid())); time.sleep(60)"
    parent = "import subprocess,sys; subprocess.run([sys.executable,'-c',sys.argv[1]])"
    with pytest.raises(ConversionFailed, match="did not finish"):
        programs.run([sys.executable, "-c", parent, child], tmp_path, timeout_s=3)
    time.sleep(0.5)
    with pytest.raises(ProcessLookupError):  # its children are stopped too
        os.kill(int(pid.read_text()), 0)


LINKED_PICTURE = """<?xml version="1.0"?>
<office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
 xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
 xmlns:xlink="http://www.w3.org/1999/xlink"
 xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"
 office:version="1.2" office:mimetype="application/vnd.oasis.opendocument.text">
<office:body><office:text><text:p>Hello<draw:frame svg:width="2cm" svg:height="2cm"
 text:anchor-type="as-char"><draw:image xlink:href="http://127.0.0.1:{port}/x.png"/>
</draw:frame></text:p></office:text></office:body></office:document>"""


def test_a_document_cannot_make_libreoffice_fetch_a_link(tmp_path: Path) -> None:
    with socket.create_server(("127.0.0.1", 0)) as server:
        server.setblocking(False)
        source = tmp_path / "linked.fodt"
        source.write_text(LINKED_PICTURE.format(port=server.getsockname()[1]))
        assert programs.convert(source, "pdf", tmp_path).is_file()
        with pytest.raises(BlockingIOError):  # nobody connected
            server.accept()


def test_a_program_that_fails_or_is_missing_is_named(tmp_path: Path) -> None:
    with pytest.raises(ConversionFailed, match="exit code 3"):
        programs.run([sys.executable, "-c", "raise SystemExit(3)"], tmp_path)
    with pytest.raises(programs.ProgramMissing, match="no-such-program"):
        programs.run(["no-such-program"], tmp_path)


def test_a_warning_about_a_workbook_is_not_damage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The workbooks of e-GP have no default style, and openpyxl warns about that."""
    load = openpyxl.load_workbook

    def load_with_warning(*args: Any, **options: Any) -> Any:
        warnings.warn("Workbook contains no default style", stacklevel=1)
        return load(*args, **options)

    book = _workbook(tmp_path / "b.xlsx")
    monkeypatch.setattr(openpyxl, "load_workbook", load_with_warning)
    assert len(read_document(book, tmp_path).pages) == 2


def test_a_missing_ocr_program_is_not_blamed_on_the_document(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = mixed_pdf(tmp_path / "scan.pdf")
    monkeypatch.setattr(shutil, "which", lambda name, **_: None)
    with pytest.raises(programs.ProgramMissing, match="tesseract"):
        read_document(source, tmp_path)


def test_a_file_libreoffice_cannot_open_is_a_document_error(tmp_path: Path) -> None:
    source = tmp_path / "missing.doc"
    with pytest.raises(ConversionFailed, match="could not open"):
        programs.convert(source, "pdf", tmp_path)
