"""Which chunks go to Claude (§10.1, §10.2 step 1), and the documents a person already read."""

from __future__ import annotations

import re
from collections.abc import Callable

import pytest

from tenderscout.db.models import KnownTemplate
from tenderscout.embeddings import embed_pending_chunks
from tenderscout.extract import advance
from tenderscout.extract.gather import gather
from tests.extract.conftest import SECURITY, TAX, Script, TenderInTest, item
from tests.llm.fake_client import FakeClaude

pytestmark = [pytest.mark.fr("FR-020"), pytest.mark.django_db]
Run = Callable[[], int]

OFFICE_HOURS = "Kindly note our office hours: 8 a.m. to 5 p.m., Monday to Friday."


def sent(fake: FakeClaude, task: str) -> set[int]:
    return {
        int(n)
        for call in fake.calls
        if call.task == task
        for n in re.findall(r'<chunk id="(\d+)"', call.user)
    }


def finish(tender: TenderInTest, ask_claude: Run) -> None:
    for _ in range(5):
        if advance(tender.id).state != "WAITING":
            return
        ask_claude()


def test_requirement_sections_are_read_and_other_text_is_not(
    tender: TenderInTest, script: Script, ask_claude: Run, fake_llm: FakeClaude
) -> None:
    evaluation = tender.chunk(TAX, page=23)
    tor = tender.chunk(
        "The system shall support 500 users.", section="Terms of Reference", page=40
    )
    hours = tender.chunk(OFFICE_HOURS, section="Invitation to Tender", page=1)
    script.extract = [item(evaluation, TAX, page=23)]

    finish(tender, ask_claude)

    assert sent(fake_llm, "EXTRACT") == {evaluation, tor}
    assert hours not in sent(fake_llm, "EXTRACT")
    # The missed-items pass reads the evaluation section and the Terms of Reference.
    assert sent(fake_llm, "MISSED_ITEMS") == {evaluation, tor}


# Text of a scope section that has none of the words that state a requirement.
STAFF = "Team leader: ten years in ERP projects; two certified functional consultants."


@pytest.mark.parametrize(
    "section",
    [
        "TERMS OF REFERENCE FOR THE SUPPORT OF THE SYSTEM",
        "5.0 SCOPE OF WORK AND MILESTONES",
        "Scope of Services",
        "Requirements of the Consultant",
        "Statement of Requirements",
        "6.0 TECHNICAL SPECIFICATIONS",
    ],
)
def test_scope_sections_always_reach_both_passes(
    tender: TenderInTest, section: str
) -> None:
    """Requirements stated in a Terms of Reference or scope were missed (ADR 0023 §15):
    such a section is read whatever its words, and the missed-items pass goes through it."""
    scope = tender.chunk(STAFF, section=section, page=7)

    found = gather(tender.id)

    assert scope in found.chunks
    assert scope in found.evaluation


@pytest.mark.parametrize(
    "title",
    [
        "Schedule_of_Requirement_Document_by_PE_TOR_for_ERP.pdf",
        "Terms of Reference - support.pdf",
        "Scope_of_Work.docx",
    ],
)
def test_a_terms_of_reference_document_is_read_in_full_by_both_passes(
    tender: TenderInTest, title: str
) -> None:
    """A TOR file's own headings (Background, Staffing ...) do not name it: its title does."""
    untitled = tender.chunk(STAFF, section="4.0 ORGANISATIONAL STRUCTURE", title=title)
    plain = tender.chunk(STAFF, section=None, title=title, page=2)

    found = gather(tender.id)

    assert {untitled, plain} <= set(found.chunks)
    assert {untitled, plain} <= set(found.evaluation)


def test_other_documents_are_not_taken_for_a_terms_of_reference(
    tender: TenderInTest,
) -> None:
    """TOR only as a word of its own: a title such as MONITORING or TORCH is not one."""
    for title in ("System_MONITORING_tool.pdf", "TORCH_price_list.pdf", "Notice.pdf"):
        chunk = tender.chunk(STAFF, section=None, title=title)
        assert chunk not in gather(tender.id).chunks


def test_vector_search_adds_what_the_words_do_not_find(tender: TenderInTest) -> None:
    hours = tender.chunk(OFFICE_HOURS, section=None, page=1)
    assert hours not in gather(tender.id).chunks

    embed_pending_chunks()

    assert hours in gather(tender.id).chunks


def test_documents_replaced_by_an_addendum_are_not_read(
    tender: TenderInTest,
) -> None:
    old = tender.chunk(TAX, title="Tender_v1.pdf")
    new = tender.chunk(TAX, title="Tender_v2.pdf")
    first = tender.document("Tender_v1.pdf")
    first.superseded_by = tender.document("Tender_v2.pdf")
    first.save()

    chunks = gather(tender.id).chunks

    assert new in chunks and old not in chunks


def test_a_reviewed_template_is_not_sent_and_its_reviewed_requirements_are_used(
    tender: TenderInTest, script: Script, ask_claude: Run, fake_llm: FakeClaude
) -> None:
    sd1 = "SD1 Self declaration that the person or tenderer is not debarred"
    form = tender.chunk(sd1, title="SD1_SD2.docx", page=2)
    reviewed = KnownTemplate.objects.create(
        sha256="ab" * 32,
        name="SD1 and SD2 forms",
        reviewed_by="Bid Manager",
        result={
            "requirements": [
                {
                    "stage": "MANDATORY",
                    "code": "SD1",
                    "requirement_type": "SELF_DECLARATION_NOT_DEBARRED",
                    "text": "Signed self declaration SD1",
                    "page": 2,
                    "snippet": sd1,
                }
            ]
        },
    )
    document = tender.document("SD1_SD2.docx")
    document.template = reviewed
    document.save()
    tax = tender.chunk(SECURITY, page=5)
    script.extract = [item(tax, SECURITY, page=5)]

    finish(tender, ask_claude)

    assert form not in sent(fake_llm, "EXTRACT") | sent(fake_llm, "MISSED_ITEMS")
    rows = {r.code: r for r in tender.requirements()}
    assert set(rows) == {"MR6", "SD1"}
    assert rows["SD1"].source_document_id == document.pk
    assert tender.citation(rows["SD1"]).match == "EXACT"
    assert rows["SD1"].confidence == 1


def test_a_template_that_nobody_reviewed_is_read(tender: TenderInTest) -> None:
    form = tender.chunk(TAX, title="SD1_SD2.docx")
    document = tender.document("SD1_SD2.docx")
    document.template = KnownTemplate.objects.create(sha256="cd" * 32, name="forms")
    document.save()

    assert form in gather(tender.id).chunks


def test_a_tender_without_documents_has_nothing_to_extract(
    tender: TenderInTest, ask_claude: Run, fake_llm: FakeClaude
) -> None:
    progress = advance(tender.id)

    assert progress.state == "DONE" and progress.saved == 0
    assert progress.notes == ["no processed document to read"]
    assert fake_llm.calls == []
