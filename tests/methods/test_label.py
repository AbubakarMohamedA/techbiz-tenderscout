"""`label_tender` reads a tender's portal field and processed documents, and stores the label."""

from __future__ import annotations

from typing import Any

import pytest

from tenderscout.db.models import AuditLog, DocChunk, Tender
from tenderscout.documents.packs import Origin
from tenderscout.methods import label_tender
from tests.db.factories import make_document, make_tender

pytestmark = [pytest.mark.fr("FR-021"), pytest.mark.django_db]

TWO_STAGE = "The Authority invites tenders by two-stage tendering for a revenue system."
SINGLE_SOURCE = (
    "Notice of intention to use single-source selection for the maintenance of the"
    " land information system."
)


def chunk(
    tender: Any,
    text: str,
    *,
    page: int = 1,
    section: str | None = None,
    **document: Any,
) -> DocChunk:
    sha = f"{tender.pk:032x}{DocChunk.objects.count():032x}"
    row = make_document(tender, sha256=sha, **document)
    return DocChunk.objects.create(
        document=row, section=section, page_from=page, page_to=page, text=text
    )


def decisions(tender: Any) -> list[dict[str, Any]]:
    rows = AuditLog.objects.filter(
        action="DECISION", entity="tender", entity_id=str(tender.pk)
    )
    return [row.details for row in rows.order_by("id")]


def test_documents_win_over_the_field_and_the_note_is_kept() -> None:
    tender = make_tender(method="Open Tender")
    part = chunk(tender, TWO_STAGE, page=2, section="Invitation to Tender")

    decision = label_tender(tender.pk)

    tender.refresh_from_db()
    assert tender.method_code == "TWO_STAGE"
    assert decision.note is not None
    [details] = decisions(tender)
    assert details["method_code"] == "TWO_STAGE"
    assert details["by"] == "DOCUMENTS"
    assert details["field"] == "Open Tender"
    assert details["note"] == decision.note
    assert details["quote"] == {
        "document_id": part.document_id,
        "page": 2,
        "snippet": TWO_STAGE,
    }


def test_single_source_intent_is_stored_and_marked_act_now() -> None:
    tender = make_tender(method=None)
    chunk(tender, SINGLE_SOURCE, section="Invitation to Tender")

    decision = label_tender(tender.pk)

    assert decision.act_now
    assert Tender.objects.get(pk=tender.pk).method_code == "SINGLE_SOURCE_INTENT"
    assert decisions(tender)[0]["act_now"] is True


def test_invitation_only_methods_set_the_flag() -> None:
    tender = make_tender(method="Request for Quotation")

    label_tender(tender.pk)

    tender.refresh_from_db()
    assert (tender.method_code, tender.is_invitation_only) == ("RFQ", True)


def test_ppra_template_files_are_not_read() -> None:
    tender = make_tender(method="Open Tender")
    chunk(tender, TWO_STAGE, origin=Origin.PPRA_TEMPLATE)

    assert label_tender(tender.pk).code == "OPEN"


def test_a_second_reading_follows_the_documents_and_records_only_changes() -> None:
    tender = make_tender(method="Open Tender")
    label_tender(tender.pk)
    label_tender(tender.pk)
    chunk(tender, TWO_STAGE, section="Invitation to Tender")

    label_tender(tender.pk)

    tender.refresh_from_db()
    assert tender.method_code == "TWO_STAGE"
    assert [d["method_code"] for d in decisions(tender)] == ["OPEN", "TWO_STAGE"]


def test_no_method_found_keeps_what_was_stored_and_records_the_note() -> None:
    tender = make_tender(method="Something New", method_code="OPEN")

    decision = label_tender(tender.pk)

    tender.refresh_from_db()
    assert decision.code is None
    assert tender.method_code == "OPEN"
    [details] = decisions(tender)
    assert details["method_code"] is None
    assert "Something New" in details["note"]
