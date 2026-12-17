"""The per-tender e-mail: subject, body and what goes with it (§14.5)."""

from __future__ import annotations

from datetime import timedelta
from html import escape
from typing import Any

import pytest
from django.utils import timezone

from common.storage import ObjectStore
from tenderscout.db.models import (
    DocChunk,
    TenderBundle,
    TenderSource,
)
from tenderscout.documents.packs import DocType
from tenderscout.facts import Observation, SourceKind, save_facts
from tenderscout.notify import Sent, send_tender_email
from tenderscout.packs.notice import notices
from tenderscout.portals.by_hand import add_intake
from tests.eligibility.asking import PERMIT, TAX, answer
from tests.eligibility.scored import METHODOLOGY, YEARS, YEARS_BANDS, in_business
from tests.facts.tenders import T17_INVITATION, T17_TDS
from tests.notify.conftest import TEAM, Configure
from tests.notify.tenders import (
    CLOSES,
    FILE_REF,
    REF,
    TITLE,
    Finished,
    attached,
    html,
    sent,
    unzipped,
)
from tests.packs.conftest import MADE_PDF

pytestmark = [
    pytest.mark.fr("FR-032"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("mail_on"),
]


def emailed(tender: Finished) -> Any:
    assert send_tender_email(tender.id, tender.store) is Sent.SENT
    [message] = sent()
    return message


# --- the subject --------------------------------------------------------------------------------
def test_subject_has_verdict_score_ref_title_and_closing_date(
    store: ObjectStore,
) -> None:
    tender = Finished(store)
    tender.scores(tender.criterion(METHODOLOGY, 100), pass_mark=60)
    message = emailed(tender)
    assert message.subject == (
        f"[TenderScout] ELIGIBLE | 70/100 | {REF} | {TITLE} | Closes {CLOSES}"
    )
    assert message.to == [TEAM]
    assert message.from_email == "TenderScout <bot@example.invalid>"


def test_subject_without_score_reference_or_closing_date(store: ObjectStore) -> None:
    tender = Finished(store, closing_at=None, tender_ref=None, passmark=70)
    assert emailed(tender).subject == (
        f"[TenderScout] NEEDS REVIEW | no score | no reference | {TITLE}"
        " | Closes: date missing"
    )


def test_a_title_cannot_add_headers_and_is_cut_at_a_word(store: ObjectStore) -> None:
    title = "Records system\r\nBcc: all@example.invalid\u202e " + "and more " * 30
    subject = emailed(Finished(store, title=title)).subject
    assert "\n" not in subject
    assert "\u202e" not in subject
    short = subject.split(" | ")[3]
    assert short.startswith("Records system Bcc: all@example.invalid and more")
    assert short.endswith((" and…", " more…"))
    assert len(short) <= 80


def test_a_tender_in_lots_shows_its_best_lot_in_the_subject(store: ObjectStore) -> None:
    tender = Finished(store, TAX | {"lot_no": "1"}, PERMIT | {"lot_no": "2"})
    message = emailed(tender)
    assert " | 100/100 (lot 1) | " in message.subject
    body = html(message)
    assert "Lot 1: Estimated score" in body
    assert "Lot 2: Estimated score" in body


# --- the body -----------------------------------------------------------------------------------
def test_body_contains_every_captured_notice_field(store: ObjectStore) -> None:
    tender = Finished(store)
    body = html(emailed(tender))
    [notice] = notices(tender.row)
    assert len(notice.fields) > 40
    for label, value in notice.fields:
        assert f"<td>{escape(label)}</td>" in body, label
        assert escape(value) in body, label
    for value in _values(TenderSource.objects.get(tender=tender.row).raw_json):
        assert escape(value) in body


def _values(record: Any, key: str = "") -> list[str]:
    """Every filled-in text or number the portal gave, without its housekeeping."""
    if isinstance(record, dict):
        skipped = {"created_at", "updated_at", "deleted_at", "pivot"}
        return [
            v for k, one in record.items() if k not in skipped for v in _values(one)
        ]
    if isinstance(record, list):
        return [v for one in record for v in _values(one)]
    return [] if record in (None, "", "-") else [str(record)]


def test_the_sections_come_in_the_order_of_the_blueprint(store: ObjectStore) -> None:
    tender = Finished(store, TAX, PERMIT)
    body = html(emailed(tender))
    headings = [
        "NEEDS REVIEW",
        "How to submit",
        "Checklist",
        "Estimated score",
        "Open on the portal",
        "The notice",
        "Document register",
        "Requirements",
        "Gaps and actions",
        "Before you submit",
    ]
    places = [body.index(f">{heading}<") for heading in headings]
    assert places == sorted(places)
    assert "A person has to check what is unclear" in body
    assert "Not answered yet: Do we hold a valid county single business permit" in body
    assert 'href="https://tenders.go.ke/tenders"' in body
    assert "This is an estimate. Evaluators decide" in body


def test_how_to_submit_is_cited_with_the_register_s_ids(store: ObjectStore) -> None:
    tender = Finished(store)
    words = "Tenders shall be deposited in the Tender Box at Maji House, Kisumu."
    document = tender.document("rfp")
    document.doc_type = DocType.TENDER_DOCUMENT
    document.save()
    DocChunk.objects.create(
        document=document,
        section="Tender Data Sheet",
        page_from=4,
        page_to=4,
        text=words,
    )
    body = html(emailed(tender))
    assert "Deliver to: Tender Box at Maji House, Kisumu" in body
    assert "TD-2 «rfp.pdf», p. 4" in body  # TD-1 is the document of the requirement
    assert escape(words.rstrip(".")) in body
    assert "Fri 16 Jan" not in body
    assert "Thu 16 Jan 2031, 11:00 EAT" in body


def test_points_we_miss_come_with_how_to_raise_them(store: ObjectStore) -> None:
    in_business(6)
    tender = Finished(store)
    years = tender.criterion(YEARS, 5, bands=YEARS_BANDS)
    tender.scores(years, tender.criterion(METHODOLOGY, 95))
    body = html(emailed(tender))
    assert "Points we miss:" in body
    assert "How to raise it:" in body
    assert "up to +2" in body


def test_documents_requirements_and_gaps_are_listed(store: ObjectStore) -> None:
    tender = Finished(store, TAX, PERMIT | {"code": "MR7"})
    tender.file("Addendum 1.pdf", b"%PDF addendum", "ADDENDUM")
    body = html(emailed(tender))
    for text in ("TD-1", "tender-document.pdf", "TD-2", "Addendum 1.pdf"):
        assert text in body
    assert "ADDENDUM" in body
    assert "TD-1 «tender-document.pdf», p. 2, MR7" in body
    gaps = body.split(">Gaps and actions<")[1]
    assert PERMIT["text"] in gaps
    assert TAX["text"] not in gaps  # we hold it
    assert "Not classified yet" in gaps


def test_conflicting_values_have_both_sources_and_open_questions_are_listed(
    store: ObjectStore,
) -> None:
    tender = Finished(store)
    blank = tender.quote("tds", "PASS MARK [INSERT POINTS]", page=12)
    save_facts(
        tender.id,
        [
            tender.seen(T17_TDS),
            tender.seen(T17_INVITATION),
            Observation("passmark", SourceKind.TDS, words="[INSERT]", quote=blank),
        ],
    )
    body = html(emailed(tender))
    assert "The documents disagree" in body
    for stated, place in ((T17_TDS, "p. 56"), (T17_INVITATION, "p. 1")):
        assert escape(stated.snippet) in body
        assert place in body
    assert "23 December 2026 11:00" in body
    assert "17 December 2026 11:00" in body
    assert "Which closing date and time applies" in body
    assert "The documents leave the pass mark blank" in body


def test_a_tender_given_by_hand_is_shown_as_added_by_hand(store: ObjectStore) -> None:
    tender = Finished(store)
    by_hand = TenderSource(tender=tender.row, portal="EGP", portal_key="ref:ORPP02")
    add_intake(by_hand, "bid-manager", ["a" * 64])
    by_hand.save()
    body = html(emailed(tender))
    assert "Added by hand" in body
    assert "bid-manager" in body
    assert "Tenders → Active → search by" in body


def test_only_a_tender_given_by_hand_says_so(store: ObjectStore) -> None:
    assert "Added by hand" not in html(emailed(Finished(store)))


def test_the_tenders_own_words_are_never_html(store: ObjectStore) -> None:
    title = "Records <img src=x onerror=alert(1)> system"
    tender = Finished(store, TAX | {"text": "<script>alert(2)</script>"}, title=title)
    body = html(emailed(tender))
    assert "<img" not in body
    assert "<script" not in body
    assert "&lt;script&gt;alert(2)" in body


def test_there_is_a_plain_text_version_too(store: ObjectStore) -> None:
    text = emailed(Finished(store)).body
    for part in ("ELIGIBLE", "How to submit", "Checklist", "Estimated score", CLOSES):
        assert part in text
    assert "<td>" not in text


# --- the attachments ----------------------------------------------------------------------------
def test_the_files_of_the_tender_are_attached(store: ObjectStore) -> None:
    tender = Finished(store)
    tender.file("Addendum 1.pdf", b"%PDF addendum", "ADDENDUM")
    files = attached(emailed(tender))
    assert list(files) == [
        f"requirements_{FILE_REF}.xlsx",
        f"{FILE_REF}_Notice.pdf",
        f"{FILE_REF}_Portal_Documents.zip",
    ]
    assert files[f"{FILE_REF}_Notice.pdf"] == MADE_PDF
    assert unzipped(files[f"{FILE_REF}_Portal_Documents.zip"]) == {
        "01_tender-document.pdf": b"%PDF tender-document",
        "02_Addendum 1.pdf": b"%PDF addendum",
    }


@pytest.mark.parametrize("verdict", ["ELIGIBLE", "NOT_ELIGIBLE"])
def test_the_draft_goes_with_it_unless_we_cannot_bid(
    store: ObjectStore, verdict: str
) -> None:
    closing = timezone.now() + timedelta(days=1)
    late = {"closing_at": closing} if verdict == "NOT_ELIGIBLE" else {}
    asks = TAX if verdict == "ELIGIBLE" else TAX | {"text": "Valid ISO 27001"}
    tender = Finished(store, asks, **late)
    if verdict == "NOT_ELIGIBLE":
        tender.row.reserved_group = "AGPO_WOMEN"
        tender.row.save()
        answer("AGPO_CERT", held=False)
    store.put("packs/draft.docx", b"PK draft", "application/zip")
    TenderBundle.objects.create(
        tender=tender.row, version=1, draft_key="packs/draft.docx"
    )
    message = emailed(tender)
    assert verdict.replace("_", " ") in message.subject
    names = list(attached(message))
    draft = f"TechBiz_Bid_Draft_{FILE_REF}_v1.docx"
    assert (draft in names) is (verdict == "ELIGIBLE")


def test_a_tender_without_documents_still_gets_its_email(store: ObjectStore) -> None:
    tender = Finished(store)
    tender.row.requirement_set.all().delete()
    tender.row.document_set.all().delete()
    message = emailed(tender)
    assert f"{FILE_REF}_Portal_Documents.zip" not in attached(message)
    assert "No requirements have been read yet." in html(message)


def test_nothing_is_sent_while_the_channel_is_off(
    store: ObjectStore, mail_on: Configure
) -> None:
    mail_on(channels=("telegram",))
    assert send_tender_email(Finished(store).id, store) is Sent.OFF
    assert sent() == []
