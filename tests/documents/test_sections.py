"""Sections of PPRA standard tender documents. The pages below are made up, with the heading forms,
contents lists, running headers and cross-references seen in the analysed tenders."""

from __future__ import annotations

from pathlib import Path

import pytest

from tenderscout.documents.sections import find_sections
from tenderscout.documents.text import Page, read_document
from tests.documents.pdfs import text_pdf

pytestmark = pytest.mark.fr("FR-019")

BODY = [
    f"{n}.1 The Tenderer shall comply with every clause of this part." for n in (1, 2)
]
CONTENTS = [
    "TABLE OF CONTENTS",
    "INVITATION TO TENDER ........................ 2",
    "PART 1 - TENDERING PROCEDURES ............... 3",
    "SECTION I - INSTRUCTIONS TO TENDERERS ....... 3",
    "SECTION II - TENDER DATA SHEET (TDS) ........ 4",
    "SECTION III - EVALUATION AND QUALIFICATION CRITERIA  5",
    "SECTION IV - TENDERING FORMS ................ 6",
    "SECTION VI - GENERAL CONDITIONS OF CONTRACT   9",
]
STANDARD_DOCUMENT = [
    ["EXAMPLE COUNTY GOVERNMENT", "TENDER NO. ECG/01/2026-2027"],
    CONTENTS,
    ["INVITATION TO TENDER", *BODY],
    ["PART 1 - TENDERING PROCEDURES", "SECTION I - INSTRUCTIONS TO TENDERERS", *BODY],
    ["SECTION II - TENDER DATA SHEET (TDS)", *BODY],
    ["SECTION III - EVALUATION AND QUALIFICATION", "CRITERIA", *BODY],
    ["Tenders are examined as Section IV, Tendering Forms, requires.", *BODY],
    ["SECTION IV - TENDERING FORMS", "FORM OF TENDER", *BODY],
    ["PRICE SCHEDULE", *BODY],
    [
        "PART 2 - PROCURING ENTITY'S REQUIREMENTS",
        "SECTION V - SCHEDULE OF REQUIREMENTS",
    ],
    ["TECHNICAL SPECIFICATIONS", *BODY],
    ["SECTION VI - GENERAL CONDITIONS OF CONTRACT", *BODY],
]
EXPECTED = [
    (None, 1),
    ("Invitation to Tender", 3),
    ("Instructions to Tenderers", 4),
    ("Tender Data Sheet", 5),
    ("Evaluation and Qualification Criteria", 6),
    ("Forms", 8),
    ("Price Schedule", 9),
    ("Schedule of Requirements", 10),
    ("Technical Specifications", 11),
    ("General Conditions of Contract", 12),
]


def _pages(*texts: str) -> list[Page]:
    return [Page(number, text) for number, text in enumerate(texts, start=1)]


def _found(*texts: str) -> list[tuple[str | None, int]]:
    return [(s.title, s.page) for s in find_sections(_pages(*texts))]


def test_headings_of_a_ppra_standard_tender_document_are_detected(
    tmp_path: Path,
) -> None:
    content = read_document(text_pdf(tmp_path / "std.pdf", STANDARD_DOCUMENT), tmp_path)
    found = [(s.title, s.page) for s in find_sections(content.pages)]
    assert found == EXPECTED


def test_no_line_is_lost_or_repeated() -> None:
    pages = _pages(*("\n".join(lines) for lines in STANDARD_DOCUMENT))
    lines = [line.text for s in find_sections(pages) for line in s.lines]
    assert lines == [line for page in STANDARD_DOCUMENT for line in page]


@pytest.mark.parametrize(
    ("heading", "title"),
    [
        ("SECTION I - INSTRUCTIONS TO TENDERERS (ITT)", "Instructions to Tenderers"),
        ("Section I - Instructions to Proposers (ITP)", "Instructions to Tenderers"),
        ("SECTION II - PROPOSAL DATA SHEET (PDS)", "Tender Data Sheet"),
        ("SECTION II - TENDER DATASHEET (TDS)", "Tender Data Sheet"),
        ("SECTION III- EVALUATION AND QUALIFICATION CRITERIA",
         "Evaluation and Qualification Criteria"),
        ("3. MANDATORY REQUIREMENTS", "Evaluation and Qualification Criteria"),
        ("EVALUATION CRITERIA:", "Evaluation and Qualification Criteria"),
        ("SECTION IV-TENDERING FORMS", "Forms"),
        ("SECTION IV - TENDERING", "Forms"),
        ("Section IV – Proposal Forms", "Forms"),
        ("SECTION VI - TECHNICAL REQUIREMENTS", "Technical Specifications"),
        ("TERMS OF REFERENCE", "Terms of Reference"),
        ("SECTION V: REQUIREMENTS OF THE INFORMATION SYSTEMS",
         "Schedule of Requirements"),
        ("SECTION VII - SPECIAL CONDITIONS OF CONTRACT",
         "Special Conditions of Contract"),
        ("SECTION VIII - SYSTEM INVENTORY TABLES",
         "Section VIII - System Inventory Tables"),
    ],
)  # fmt: skip
def test_heading_forms(heading: str, title: str) -> None:
    assert _found(f"{heading}\n{BODY[0]}") == [(title, 1)]


@pytest.mark.parametrize(
    "line",
    [
        "Section III, Evaluation and Qualification Criteria",
        "Section V and (a) as a matter of law or official regulations, the",
        "The evaluation criteria are set out below.",
        "Price schedule",
        "Section 4",
        "PROCURING ENTITY'S REQUIREMENTS (INCLUDING ACTIVITIES, SCHEDULES)",
        "Technical specifications of the equipment the Tenderer offers to supply",
    ],
)
def test_lines_that_are_not_headings(line: str) -> None:
    assert _found(f"{line}\n{BODY[0]}") == [(None, 1)]


def test_a_running_header_starts_the_section_once() -> None:
    header = "Section VII – Technical Requirements          {}"
    texts = [f"{header.format(n)}\n{BODY[0]}" for n in (240, 241, 242)]
    assert _found(*texts) == [("Technical Specifications", 1)]


def test_a_contents_list_without_page_numbers_is_not_a_row_of_sections() -> None:
    listing = (
        "6.1 The tender document consists of:\nPART 1 - Tendering Procedures\n"
        "Section I - Instructions to Tenderers\nSection II - Tender Data Sheet\n"
        "Section III - Evaluation and Qualification Criteria\n"
        "Section IV - Tendering Forms"
    )
    first = f"SECTION I - INSTRUCTIONS TO TENDERERS\n{BODY[0]}"
    assert _found(first, f"{listing}\n{BODY[1]}") == [("Instructions to Tenderers", 1)]


def test_a_workbook_has_one_section_per_sheet() -> None:
    pages = [Page(1, "a", title="Price Schedule"), Page(2, "PRICE SCHEDULE", title="B")]
    found = [(s.title, s.page) for s in find_sections(pages)]
    assert found == [("Price Schedule", 1), ("B", 2)]


def test_pages_without_text_give_no_section() -> None:
    assert find_sections(_pages("", "\n \n")) == []


def test_capitals_that_name_a_numbered_section_elsewhere_do_not_start_it() -> None:
    texts = [
        "SECTION II - TENDER DATA SHEET (TDS)",
        "SPECIAL CONDITIONS OF CONTRACT (SCC)",
        "SECTION III - EVALUATION AND QUALIFICATION CRITERIA",
        "TECHNICAL SPECIFICATIONS",
        "TECHNICAL EVALUATION",
        "DATA SHEET",
        "SECTION VII - SPECIAL CONDITIONS OF CONTRACT",
    ]
    assert _found(*texts) == [
        ("Tender Data Sheet", 1),
        ("Evaluation and Qualification Criteria", 3),
        ("Technical Specifications", 4),
        ("Evaluation and Qualification Criteria", 5),  # back to the section we are in
        ("Special Conditions of Contract", 7),
    ]


def test_clauses_of_the_instructions_and_conditions_are_not_sections() -> None:
    texts = ["PART I: INSTRUCTIONS TO TENDERERS", "10. TECHNICAL SPECIFICATIONS"]
    assert _found(*texts) == [("Instructions to Tenderers", 1)]


def test_a_form_after_a_sub_section_leads_back_to_the_forms() -> None:
    texts = ["SECTION IV - TENDERING FORMS", "PRICE SCHEDULE", "FORM FIN - 3.1"]
    assert _found(*texts) == [("Forms", 1), ("Price Schedule", 2), ("Forms", 3)]
    assert _found("FORM OF TENDER") == [("Forms", 1)]


@pytest.mark.parametrize("before", ["WILL SATISFY THE", "IN THE SCC AND/ OR", "ITT 6,"])
def test_the_rest_of_a_sentence_in_capitals_is_not_a_heading(before: str) -> None:
    """The PDFs e-GP makes have all their text in capitals."""
    assert _found(f"{BODY[0]}\n{before}\nTECHNICAL REQUIREMENTS") == [(None, 1)]


def test_a_contents_list_with_item_letters_is_not_a_row_of_sections() -> None:
    listing = (
        "PART 1: TENDERING PROCEDURES\nI)  SECTION I - INSTRUCTIONS TO TENDERERS\n"
        "II)  SECTION II - TENDER DATA SHEET (TDS)\n"
        "PART 2: PROCURING ENTITY'S REQUIREMENTS\nV)  SECTION V - ACTIVITY SCHEDULE"
    )
    assert _found(listing) == [(None, 1)]


def test_a_contents_list_with_entries_far_apart_is_recognised_by_page_numbers() -> None:
    clauses = "\n".join(f"{n}. A clause of this section  {n}" for n in range(1, 12))
    entries = (
        "Section I - Instructions to Tenderers",
        "Section II - Tender Data Sheet (TDS)",
        "Section III - Evaluation and Qualification Criteria",
    )
    listing = "\n".join(f"{e}  {n}\n{clauses}" for n, e in enumerate(entries, 1))
    assert _found(listing) == [(None, 1)]


def test_a_contents_entry_with_an_item_letter_is_never_a_heading() -> None:
    """The list may run over a page break, so that only one entry is on a page."""
    assert _found("ii)  Section II - Tendering Data Sheet (TDS)") == [(None, 1)]
