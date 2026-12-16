"""Every file of an e-GP pack gets its labels, from the folder it is in and from its content."""

from __future__ import annotations

from pathlib import Path

import pytest

from tenderscout.documents.errors import ArchiveRefused
from tenderscout.documents.filetype import FileType
from tenderscout.documents.packs import DocFamily, Pack, PackFile, read_pack
from tests.documents import egp
from tests.documents.pdfs import text_pdf

pytestmark = pytest.mark.fr("FR-071")


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    path = tmp_path / "unpacked"
    path.mkdir()
    return path


def _one(pack: Pack, path: str) -> PackFile:
    [found] = [f for f in pack.files if f.member.name == path]
    return found


def _read(tmp_path: Path, folder: Path, files: dict[str, bytes]) -> Pack:
    return read_pack(egp.write_zip(tmp_path / "pack.zip", files), folder)


def test_every_file_gets_an_origin_a_type_and_forms_a_title(
    tmp_path: Path, folder: Path
) -> None:
    pack = read_pack(egp.make_pack(tmp_path), folder)
    labels = {
        f.member.name: (f.origin, f.doc_type, f.form_id, f.form_title)
        for f in pack.files
    }
    ccc = "8 FORM CCC-1 SUMMARY SHEET- CURRENT CONTRACT COMMITMENTS"
    cbq = egp.QUESTIONNAIRE["B1"]
    assert labels == {
        egp.MAIN: ("EGP_GENERATED", "TENDER_DOCUMENT", None, None),
        egp.FORMS + "40001_8 \tFORM CCC-....xlsx": (
            "EGP_GENERATED", "OTHER", "CCC", ccc,
        ),
        egp.FORMS + "40001_FORM CON-1 T....xlsx": (
            "EGP_GENERATED", "OTHER", "CBQ", cbq,
        ),
        egp.FORMS + "40001_FORM FIN – 1....xlsx": (
            "EGP_GENERATED", "OTHER", "FIN_SITUATION", "FORM FIN – 1 FINANCIAL SITUATION",
        ),
        egp.PRICES + "40001_PRICE SCHEDU....xlsx": (
            "EGP_GENERATED", "PRICE_SCHEDULE", "PRICE", "PRICE SCHEDULE FORM",
        ),
        egp.TOR + "TOR for the recor....pdf": ("PE", "TOR", None, None),
        egp.BY_PE + "INVITATION TO TENDER - RECORDS.pdf": ("PE", "NOTICE", None, None),
        egp.BY_PPRA + "Annex 1.docx": ("PPRA_TEMPLATE", "OTHER", None, None),
        egp.BY_PPRA + "Annex 1_1.docx": ("PPRA_TEMPLATE", "OTHER", None, None),
        egp.SCORES: ("EGP_GENERATED", "OTHER", "MARK_SCORE", "Mark & Score"),
    }  # fmt: skip


def test_two_forms_with_the_same_cut_name_are_told_apart_by_their_title(
    tmp_path: Path, folder: Path
) -> None:
    path = egp.FORMS + "40001_TENDERERS QU....xlsx"
    general = egp.workbook({"B1": "TENDERERS QUALIFICATION - GENERAL EXPERIENCE"})
    specific = egp.workbook({"B1": "TENDERERS QUALIFICATION - SPECIFIC EXPERIENCE"})
    archive = egp.write_zip(
        tmp_path / "pack.zip", {path: general, "x" * len(path): specific}
    )
    # A dictionary cannot hold one name twice; a ZIP can.
    archive.write_bytes(
        archive.read_bytes().replace(b"x" * len(path), path.encode("ascii"))
    )
    pack = read_pack(archive, folder)
    assert [f.member.name for f in pack.files] == [path, path]
    assert [(f.form_id, f.form_title) for f in pack.files] == [
        ("EXP_GENERAL", "TENDERERS QUALIFICATION - GENERAL EXPERIENCE"),
        ("EXP_SPECIFIC", "TENDERERS QUALIFICATION - SPECIFIC EXPERIENCE"),
    ]


def test_a_missing_mark_and_score_workbook_is_not_an_error(
    tmp_path: Path, folder: Path
) -> None:
    pack = read_pack(egp.make_pack(tmp_path, scored=False), folder)
    assert pack.scoring_workbook is None
    assert pack.scoring == "no scoring workbook"


def test_the_mark_and_score_workbook_is_found_by_its_title(
    tmp_path: Path, folder: Path
) -> None:
    pack = read_pack(egp.make_pack(tmp_path), folder)
    assert pack.scoring_workbook == _one(pack, egp.SCORES)
    assert pack.scoring == "scoring workbook"


def test_names_with_tabs_dashes_or_no_utf8_flag_are_safe_and_the_path_is_kept(
    tmp_path: Path, folder: Path
) -> None:
    tab = egp.BY_PE + "8 \tNotes   of‮ meeting.pdf"
    pdf = text_pdf(tmp_path / "x.pdf", [["x"]]).read_bytes()
    archive = egp.write_zip(
        tmp_path / "pack.zip", {tab: pdf, egp.BY_PE + "FIN XXX 2.pdf": pdf}
    )
    # Only now does the name hold a dash: the ZIP does not say that it is UTF-8.
    archive.write_bytes(archive.read_bytes().replace(b"XXX", "–".encode()))
    pack = read_pack(archive, folder)
    assert [f.member.name for f in pack.files] == [tab, egp.BY_PE + "FIN – 2.pdf"]
    assert [f.title for f in pack.files] == ["8 Notes of meeting", "FIN – 2"]
    assert [f.member.path.name for f in pack.files] == ["0001", "0002"]


def test_an_old_name_that_is_not_utf8_stays_as_the_zip_gives_it(
    tmp_path: Path, folder: Path
) -> None:
    archive = egp.write_zip(tmp_path / "pack.zip", {"Document by PE/caf#.pdf": b"x"})
    archive.write_bytes(archive.read_bytes().replace(b"caf#", b"caf\x82"))  # cp437
    assert read_pack(archive, folder).files[0].member.name == "Document by PE/café.pdf"


def test_a_repaired_name_is_still_checked(tmp_path: Path, folder: Path) -> None:
    archive = egp.write_zip(tmp_path / "pack.zip", {"a/../../x.pdf": b"x"})
    with pytest.raises(ArchiveRefused):
        read_pack(archive, folder)


@pytest.mark.parametrize(
    ("scope", "family"),
    [
        (egp.IS_SCOPE, DocFamily.PPRA_IS),
        (
            "THE TENDERING DOCUMENT IS FOR THE DELIVERY OF NON-CONSULTING SERVICES, AS",
            DocFamily.PPRA_NONCONSULT,
        ),
        ("THE STANDARD FORMS IN THIS RFQ MAY BE USED", DocFamily.PPRA_RFQ),
        ("INVITES TENDERS FOR WORKS CONTRACT. NON-CONSULTING SERVICES", None),
    ],
)
def test_the_family_comes_from_the_first_clause_of_the_main_document(
    tmp_path: Path, folder: Path, scope: str, family: DocFamily | None
) -> None:
    pack = _read(tmp_path, folder, {egp.MAIN: egp.main_pdf(tmp_path, scope)})
    assert pack.doc_family is family


@pytest.mark.parametrize(
    ("path", "doc_type"),
    [
        (egp.BY_PE + "ADDENDUM NO 1.pdf", "ADDENDUM"),
        (egp.BY_PE + "ERP TENDER NOTICE.pdf", "NOTICE"),
        (egp.BY_PE + "site plan.pdf", "OTHER"),
        (egp.TOR + "BOQ - DAM.pdf", "BOQ"),
        (egp.TOR + "Q3 DOCUMENT 7.pdf", "TOR"),
        (egp.MANDATORY + "Price Schedule Breakdown.pdf", "PRICE_SCHEDULE"),
        (egp.MANDATORY + "CLAUSE MINIMUM TECHNICAL SPECIFICATIONS.pdf", "TOR"),
        (egp.MANDATORY + "FORM OF TENDER-SECURING DECLARATION.pdf", "OTHER"),
        ("Notice.pdf", "NOTICE"),
        ("some other folder/file.pdf", "OTHER"),
    ],
)
def test_the_entitys_own_files_get_a_type_from_their_name(
    tmp_path: Path, folder: Path, path: str, doc_type: str
) -> None:
    pdf = text_pdf(tmp_path / "x.pdf", [["x"]]).read_bytes()
    [file] = _read(tmp_path, folder, {path: pdf}).files
    assert (file.origin, file.doc_type) == ("PE", doc_type)


@pytest.mark.parametrize(
    "path",
    [
        "Contract & Other Forms/LETTER OF AWARD.docx",
        "Schedule of Requirement/Document Upload By PPRA/NOTES ON REQUIREME....docx",
        egp.MANDATORY + "SELF-DECLARATION FORMS SD1 and SD2.docx",
    ],
)
def test_ppra_material_is_labelled_as_such(
    tmp_path: Path, folder: Path, path: str
) -> None:
    [file] = _read(tmp_path, folder, {path: b"x"}).files
    assert (file.origin, file.doc_type) == ("PPRA_TEMPLATE", "OTHER")


def test_one_bad_file_does_not_stop_the_pack(tmp_path: Path, folder: Path) -> None:
    files = {
        egp.MAIN: b"%PDF-1.4 damaged",
        egp.FORMS + "40001_broken.xlsx": b"not a workbook",
        egp.PRICES + "40001_half.xlsx": egp.questionnaire()[:200],
        egp.BY_PE + "Notice.pdf": b"MZ a program",
    }
    pack = _read(tmp_path, folder, files)
    assert [(f.origin, f.doc_type, f.file_type, f.form_title) for f in pack.files] == [
        ("PE", "OTHER", FileType.PDF, None),
        ("EGP_GENERATED", "OTHER", None, None),
        ("EGP_GENERATED", "PRICE_SCHEDULE", FileType.ZIP, None),
        ("PE", "NOTICE", None, None),
    ]
    assert pack.doc_family is None
