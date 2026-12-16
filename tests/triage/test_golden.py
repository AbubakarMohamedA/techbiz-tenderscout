"""FR-074's listed tests on the analysed tenders (blueprint §9.3.1, §9.7.1, §11.2).

T12, T14, T18 and T21 are held back: the rules were written without them, and these tests only
measure the rules on them. No held-back title or text is printed."""

from __future__ import annotations

import pytest

from tenderscout.db.models import DocChunk
from tenderscout.documents.packs import DocType
from tenderscout.facts import SourceKind
from tenderscout.methods import identify
from tenderscout.triage import (
    Priority,
    RequirementLine,
    Triage,
    TriageInput,
    WorkType,
    digest,
    in_main_queue,
    triage,
    triage_tender,
)
from tests.db.factories import make_document, make_tender
from tests.triage.sources import passages, recorded_requirements, title

pytestmark = pytest.mark.fr("FR-074")


def _triage(tid: str, *, category: str | None = None) -> Triage:
    texts = passages(tid)
    method = identify(None, texts).code
    return triage(
        TriageInput(
            title=title(tid), method_code=method, passages=texts, category=category
        )
    )


@pytest.mark.parametrize(
    ("tid", "work_type"),
    [
        ("T16", WorkType.LICENCES_ONLY),
        ("T17", WorkType.LICENCES_ONLY),
        ("T18", WorkType.SUPPORT_MAINTENANCE),
    ],
)
def test_licence_and_support_tenders_have_nothing_to_build(
    tid: str, work_type: WorkType
) -> None:
    result = _triage(tid)

    assert result.work.work_type is work_type
    assert result.nothing_to_build
    assert result.to_digest and not result.needs_draft
    assert result.reason


def test_t21_is_kept_as_buildable_although_its_documents_are_goods_type() -> None:
    result = _triage("T21", category="GOODS")

    assert result.work.work_type in WorkType.buildable()
    assert not result.nothing_to_build
    assert result.needs_draft and not result.to_digest


def test_t13_stores_atos_as_named_supplier_and_goes_to_the_digest_with_no_draft() -> (
    None
):
    result = _triage("T13")

    assert result.method_code == "DIRECT"
    assert result.named_supplier is not None
    assert result.named_supplier.startswith("Atos Information Technology")
    assert result.to_digest and not result.needs_draft
    assert result.reason and "Atos" in result.reason


@pytest.mark.django_db
def test_t13_named_supplier_is_stored_and_the_digest_shows_it() -> None:
    tender = make_tender(title=title("T13"), method_code="DIRECT")
    for n, passage in enumerate(
        p for p in passages("T13") if p.source is SourceKind.TOR
    ):
        document = make_document(
            tender, doc_type=DocType.TOR, sha256=f"{n:064x}", storage_key=f"docs/{n}"
        )
        DocChunk.objects.create(
            document=document,
            page_from=passage.page,
            page_to=passage.page,
            text=passage.text,
        )

    triage_tender(tender.pk)

    tender.refresh_from_db()
    assert tender.named_supplier.startswith("Atos Information Technology")
    assert not in_main_queue(tender)
    [line] = digest()
    assert line.tender_id == tender.pk
    assert "Atos" in line.reason


def test_t14_documents_disagree_on_the_method_and_a_low_priority_note_says_confirm() -> (
    None
):
    result = _triage("T14")

    [note] = result.notes
    assert note.priority is Priority.LOW
    assert note.text.startswith("Confirm the method")
    assert len(note.readings) >= 2  # both documents, each with its words
    assert len({reading.code for reading in note.readings}) >= 2


def test_t12_mandatory_agpo_youth_certificate_reserves_the_open_tender() -> None:
    """The bot's own recorded requirements (FR-020) are the input; no source text needed."""
    lines = [
        RequirementLine(
            stage=r["stage"],
            requirement_type=r["requirement_type"],
            text=r["text"],
            snippet=r["source_snippet"],
        )
        for r in recorded_requirements("T12")
    ]

    result = triage(
        TriageInput(
            title=title("T12"),
            method_code="OPEN",
            requirements=lines,
            agpo_field=False,
        )
    )

    assert result.method_code == "OPEN"
    assert result.reservation is not None
    assert result.reservation.group == "AGPO_YOUTH"
    assert result.reservation.basis == "DE_FACTO"
