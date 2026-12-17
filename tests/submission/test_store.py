"""`record_submission` stores the channel and venue on the tender, the whole record with its citations
in a DECISION audit row (and the training record, when there is one), and warns when the entity
usually submits another way (§8.3.4)."""

from __future__ import annotations

import datetime as dt
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from tenderscout.db.models import (
    AuditLog,
    DocChunk,
    Document,
    ProcuringEntity,
    TenderSource,
    TrainingRecord,
)
from tenderscout.documents.packs import DocType, Origin
from tenderscout.submission import (
    Channel,
    how_to_submit_box,
    record_submission,
    usual_channel,
)
from tests.db.factories import make_document, make_tender

pytestmark = [pytest.mark.fr("FR-022"), pytest.mark.django_db]

EAT = ZoneInfo("Africa/Nairobi")


def entity(name: str = "Lakeside Water Board") -> ProcuringEntity:
    return ProcuringEntity.objects.create(name=name, name_normalised=name.upper())


def document(tender: Any, **values: Any) -> Any:
    n = Document.objects.count()
    return make_document(
        tender, sha256=f"{tender.pk:032x}{n:032x}", storage_key=f"d/{n}", **values
    )


def chunk(
    tender: Any, text: str, *, section: str = "Tender Data Sheet", page: int = 1
) -> Any:
    doc = document(tender, doc_type=DocType.TENDER_DOCUMENT)
    return DocChunk.objects.create(
        document=doc, section=section, page_from=page, page_to=page, text=text
    )


def decisions(tender: Any) -> list[dict[str, Any]]:
    rows = AuditLog.objects.filter(
        action="DECISION",
        entity="tender",
        entity_id=str(tender.pk),
        details__decision="submission",
    )
    return [row.details for row in rows.order_by("id")]


def test_physical_tender_is_stored_with_venue_and_recorded_once() -> None:
    tender = make_tender(tender_ref="LWB/T/012", pe=entity())
    chunk(
        tender,
        "Tenders shall be deposited in the Tender Box at Maji House, Kisumu. The tenderer"
        " shall submit one (1) original and one (1) copy.",
        page=4,
    )

    found = record_submission(tender.pk)
    record_submission(tender.pk)

    tender.refresh_from_db()
    assert found.channel is Channel.PHYSICAL
    assert tender.submission_method == "PHYSICAL"
    assert tender.submission_venue == "Tender Box at Maji House, Kisumu"
    [details] = decisions(tender)
    assert details["channel"] == "PHYSICAL"
    assert details["copies"]["value"] == "1 original + 1 copy"
    assert details["copies"]["page"] == 4
    assert details["copies"]["document_id"] is not None
    assert details["warning"] is None


def test_egp_tender_takes_envelopes_and_forms_from_the_pack() -> None:
    tender = make_tender()
    TenderSource.objects.create(tender=tender, portal="EGP", portal_key="40001")
    document(
        tender,
        origin=Origin.EGP_GENERATED,
        doc_type=DocType.OTHER,
        pack_path="Bidding Form/Non-Financial For.../40001_FORM_OF_TEND....xlsx",
        form_title="FORM OF TENDER",
    )
    document(
        tender,
        origin=Origin.EGP_GENERATED,
        doc_type=DocType.PRICE_SCHEDULE,
        pack_path="Bidding Form/Financial/40001_PRICE_SCHEDU....xlsx",
        form_title="PRICE SCHEDULE FORM",
    )
    document(tender, origin=Origin.PE, doc_type=DocType.TOR, pack_path="Schedule/x.pdf")

    found = record_submission(tender.pk)

    tender.refresh_from_db()
    assert tender.submission_method == "EGP"
    assert tender.submission_venue is None
    assert found.egp_envelopes() == {
        "Non-Financial Forms": ["Form of Tender"],
        "Financial": ["Price Schedule Form"],
    }
    [details] = decisions(tender)
    assert details["egp_forms"][0]["envelope"] == "Non-Financial Forms"
    assert details["egp_forms"][0]["document_id"] is not None


def test_ppip_fields_are_read_from_the_stored_record() -> None:
    tender = make_tender()
    TenderSource.objects.create(
        tender=tender,
        portal="PPIP",
        portal_key="ocds-x-1",
        raw_json={
            "venue": "County Hall, Room 4",
            "submission_methods": [{"id": 11, "code": "written"}],
        },
    )

    found = record_submission(tender.pk)

    tender.refresh_from_db()
    assert found.channel is Channel.PHYSICAL
    assert (tender.submission_method, tender.submission_venue) == (
        "PHYSICAL",
        "County Hall, Room 4",
    )


def test_mixed_submission_is_stored_as_mixed_with_its_parts() -> None:
    tender = make_tender()
    TenderSource.objects.create(tender=tender, portal="EGP", portal_key="40002")
    chunk(
        tender,
        "Tenders shall be submitted online through the e-GP portal. In addition, a hard copy"
        " shall be delivered to the tender box at County Hall, Nyeri.",
    )

    record_submission(tender.pk)

    tender.refresh_from_db()
    assert tender.submission_method == "MIXED"
    [details] = decisions(tender)
    assert [part["channel"] for part in details["parts"]] == ["EGP", "PHYSICAL"]
    assert details["parts"][1]["cite"]["snippet"].startswith("In addition, a hard copy")


def test_entitys_usual_channel_is_counted_from_its_other_tenders() -> None:
    board = entity()
    for _ in range(3):
        make_tender(pe=board, submission_method="PHYSICAL")
    make_tender(pe=board, submission_method="EGP")
    make_tender(pe=entity("Other Board"), submission_method="EGP")
    tender = make_tender(pe=board)
    TenderSource.objects.create(tender=tender, portal="EGP", portal_key="40003")

    usual = usual_channel(board.pk, exclude_tender_id=tender.pk)
    found = record_submission(tender.pk)

    assert usual is not None
    assert (usual.channel, usual.tenders, usual.of) == (Channel.PHYSICAL, 3, 4)
    assert found.warning is not None
    assert "Lakeside Water Board" in found.warning
    assert decisions(tender)[0]["warning"] == found.warning


def test_no_usual_channel_with_too_few_tenders_or_no_majority() -> None:
    board = entity()
    make_tender(pe=board, submission_method="PHYSICAL")
    make_tender(pe=board, submission_method="PHYSICAL")
    assert usual_channel(board.pk) is None
    make_tender(pe=board, submission_method="EGP")
    make_tender(pe=board, submission_method="EGP")
    assert usual_channel(board.pk) is None
    assert usual_channel(None) is None


def test_the_training_record_gets_the_submission_when_there_is_one() -> None:
    tender = make_tender()
    TenderSource.objects.create(tender=tender, portal="EGP", portal_key="40004")
    TrainingRecord.objects.create(tender=tender, status="EXTRACTED")

    record_submission(tender.pk)

    record = TrainingRecord.objects.get(pk=tender.pk)
    assert record.submission is not None
    assert record.submission["channel"] == "EGP"


def test_nothing_found_keeps_what_was_stored() -> None:
    tender = make_tender(submission_method="EGP", submission_venue=None)

    found = record_submission(tender.pk)

    tender.refresh_from_db()
    assert found.channel is None
    assert tender.submission_method == "EGP"


def test_the_box_for_a_stored_tender_uses_the_alert_date() -> None:
    closing = dt.datetime(2027, 2, 3, 11, 0, tzinfo=EAT)
    tender = make_tender(closing_at=closing, tender_ref="B/2", pe=entity())
    TenderSource.objects.create(tender=tender, portal="EGP", portal_key="40005")

    box = [line.text for line in how_to_submit_box(tender.pk)]

    assert box[0] == "Channel: online on e-GP"
    assert "Deadline: Wed 3 Feb 2027, 11:00 EAT" in box
