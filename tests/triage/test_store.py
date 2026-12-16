"""`triage_tender` stores the triage on the tender, and the digest lists every tender kept out of
the main queue with its reason (§9.3.1). Triaged-out tenders stay searchable."""

from __future__ import annotations

from typing import Any

import pytest

from tenderscout.db.models import AuditLog, DocChunk, Requirement, Tender
from tenderscout.documents.packs import DocType
from tenderscout.embeddings import embed_pending_chunks, search_chunks
from tenderscout.triage import digest, in_main_queue, triage_tender
from tests.db.factories import make_document, make_tender

pytestmark = [pytest.mark.fr("FR-074"), pytest.mark.django_db]


def chunk(
    tender: Any, text: str, *, doc_type: str = DocType.TOR, page: int = 1
) -> DocChunk:
    n = DocChunk.objects.count()
    document = make_document(
        tender,
        doc_type=doc_type,
        sha256=f"{tender.pk:032x}{n:032x}",
        storage_key=f"d/{n}",
    )
    return DocChunk.objects.create(
        document=document, page_from=page, page_to=page, text=text
    )


def decisions(tender: Any) -> list[dict[str, Any]]:
    rows = AuditLog.objects.filter(
        action="DECISION",
        entity="tender",
        entity_id=str(tender.pk),
        details__decision="triage",
    )
    return [row.details for row in rows.order_by("id")]


def test_the_triage_is_stored_on_the_tender_and_recorded_once() -> None:
    tender = make_tender(title="Provision of annual Oracle database support licences")

    triage_tender(tender.pk)
    triage_tender(tender.pk)

    tender.refresh_from_db()
    assert tender.work_type == "LICENCES_ONLY"
    assert tender.nothing_to_build is True
    assert tender.named_supplier is None
    [details] = decisions(tender)
    assert details["work_type"] == "LICENCES_ONLY"
    assert details["to_digest"] is True
    assert details["reason"].startswith("Nothing to build")


def test_a_buildable_tender_is_stored_as_such_and_stays_in_the_main_queue() -> None:
    tender = make_tender(title="Design and development of a county revenue system")

    triage_tender(tender.pk)

    tender.refresh_from_db()
    assert (tender.work_type, tender.nothing_to_build) == ("NEW_BUILD", False)
    assert in_main_queue(tender)
    assert digest() == []


def test_the_reservation_is_stored_from_the_mandatory_certificate() -> None:
    tender = make_tender(title="Supply of a system", method_code="OPEN", is_agpo=False)
    Requirement.objects.create(
        tender=tender,
        stage="MANDATORY",
        requirement_type="AGPO_CERT",
        text="Attach valid AGPO certificate (Youth)",
    )

    triage_tender(tender.pk)

    tender.refresh_from_db()
    assert (tender.reserved_group, tender.reserved_basis) == ("AGPO_YOUTH", "DE_FACTO")
    assert tender.method_code == "OPEN"


def test_every_triaged_out_tender_stays_searchable_and_is_in_the_digest_with_its_reason() -> (
    None
):
    licences = make_tender(title="Renewal of antivirus licences for three years")
    support = make_tender(title="Support and maintenance of the payroll system")
    direct = make_tender(
        title="Upgrade of the land information system", method_code="DIRECT"
    )
    buildable = make_tender(title="Development of a mobile app for county revenue")
    words = {
        licences: "antivirus endpoint licence renewal",
        support: "payroll helpdesk response times",
        direct: "land registry parcels upgrade",
        buildable: "mobile revenue app screens",
    }
    for tender, text in words.items():
        chunk(tender, text)
        triage_tender(tender.pk)
    embed_pending_chunks()

    lines = {line.tender_id: line for line in digest()}

    assert set(lines) == {licences.pk, support.pk, direct.pk}
    assert lines[licences.pk].reason.startswith("Nothing to build: licences only")
    assert lines[support.pk].reason.startswith(
        "Nothing to build: support and maintenance"
    )
    assert lines[direct.pk].reason == "Direct procurement: nothing to bid."
    assert lines[licences.pk].title == licences.title
    for tender, text in words.items():
        assert Tender.objects.filter(pk=tender.pk, status="OPEN").exists()
        [hit] = search_chunks(text, limit=1, tender_id=tender.pk)
        assert hit.chunk.text == text
        tender.refresh_from_db()
    assert not any(in_main_queue(t) for t in (licences, support, direct))
    assert in_main_queue(buildable)


def test_the_digest_carries_the_low_priority_method_note() -> None:
    tender = make_tender(title="Support of the ERP", method_code="DIRECT")
    chunk(tender, "Procurement Method: Direct Procurement", doc_type=DocType.NOTICE)
    chunk(tender, "This is an open national tender.", doc_type=DocType.NOTICE, page=2)

    triage_tender(tender.pk)

    [line] = digest()
    [note] = line.notes
    assert note.startswith("Confirm the method")
