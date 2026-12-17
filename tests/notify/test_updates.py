"""A changed or cancelled tender: a reply in the same thread (§14.5, §8.4)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from common.storage import ObjectStore
from tenderscout.db.models import ProcessingLedger, TenderChannelRef
from tenderscout.notify import Sent, send_tender_email
from tests.eligibility.asking import answer
from tests.notify.conftest import TEAM, Configure
from tests.notify.tenders import (
    FILE_REF,
    REF,
    TITLE,
    Finished,
    attached,
    header,
    html,
    rows,
    sent,
    unzipped,
)

pytestmark = [
    pytest.mark.fr("FR-032"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("mail_on"),
]
MOVED = {
    "what": "closing_at",
    "before": "2031-01-16T08:00:00+00:00",
    "after": "2031-01-23T08:00:00+00:00",
}


def updated(tender: Finished) -> None:
    """An addendum moves the closing date by a week."""
    tender.file("Addendum 1.pdf", b"%PDF addendum", "ADDENDUM")
    tender.row.closing_at = datetime(2031, 1, 23, 8, 0, tzinfo=UTC)
    tender.row.save()
    added = {"what": "addenda", "added": ["900"]}
    tender.evaluated(2, MOVED, added)


def test_an_update_replies_in_the_thread_with_what_changed(store: ObjectStore) -> None:
    tender = Finished(store)
    assert send_tender_email(tender.id, store) is Sent.SENT
    updated(tender)
    assert send_tender_email(tender.id, store) is Sent.SENT
    first, second = sent()
    root = header(first, "Message-ID")
    assert TenderChannelRef.objects.get(tender=tender.row).email_thread_message_id == (
        root
    )
    assert header(second, "In-Reply-To") == header(second, "References") == root
    assert header(second, "Message-ID") != root
    assert second.subject.startswith("UPDATED: [TenderScout] ELIGIBLE | ")
    assert second.subject.endswith(f"| {REF} | {TITLE} | Closes Thu 23 Jan 2031 11:00")
    body = html(second)
    box = body.split(">What changed<")[1].split(">How to submit<")[0]
    assert body.index(">What changed<") < body.index(">ELIGIBLE<")
    assert "Closing date: Thu 16 Jan 2031 11:00 → Thu 23 Jan 2031 11:00" in box
    assert "Addendum 1.pdf" in box
    assert "What changed" not in html(first)


def test_an_update_attaches_only_the_new_documents(store: ObjectStore) -> None:
    tender = Finished(store)
    send_tender_email(tender.id, store)
    updated(tender)
    send_tender_email(tender.id, store)
    files = attached(sent()[1])
    assert list(files) == [f"{FILE_REF}_New_Documents_v2.zip"]
    [archive] = files.values()
    assert unzipped(archive) == {"02_Addendum 1.pdf": b"%PDF addendum"}


def test_a_changed_verdict_is_told(store: ObjectStore) -> None:
    tender = Finished(store)
    send_tender_email(tender.id, store)
    answer("TAX_COMPLIANCE", held=None)
    tender.evaluated(2, {"what": "listing"})
    send_tender_email(tender.id, store)
    box = html(sent()[1]).split(">What changed<")[1]
    assert "Verdict: ELIGIBLE → NEEDS REVIEW" in box
    assert "The notice on the portal was edited" in box


def test_changes_that_were_never_emailed_are_told_too(
    store: ObjectStore, mail_on: Configure
) -> None:
    tender = Finished(store)
    send_tender_email(tender.id, store)
    updated(tender)
    tender.evaluated(3, {"what": "documents", "removed": ["5", "6"]})
    send_tender_email(tender.id, store)
    box = html(sent()[1]).split(">What changed<")[1]
    assert "Closing date:" in box  # of version 2
    assert "2 files are no longer on the portal" in box


def test_who_joins_later_gets_everything_once_and_the_others_the_update(
    store: ObjectStore, mail_on: Configure
) -> None:
    tender = Finished(store)
    send_tender_email(tender.id, store)
    updated(tender)
    mail_on(TEAM, "new@example.invalid")
    send_tender_email(tender.id, store)
    _, update, full = sent()
    assert (update.to, full.to) == ([TEAM], ["new@example.invalid"])
    assert not full.subject.startswith("UPDATED")
    assert f"{FILE_REF}_Portal_Documents.zip" in attached(full)
    assert header(update, "Message-ID") != header(full, "Message-ID")


def test_who_was_told_before_hears_that_the_verdict_fell(
    store: ObjectStore, mail_on: Configure
) -> None:
    """Contributors get ELIGIBLE only, but may already be working on this one."""
    mail_on(BID_MANAGER=["bm@example.invalid"], BID_CONTRIBUTOR=["bc@example.invalid"])
    tender = Finished(store)
    send_tender_email(tender.id, store)
    answer("TAX_COMPLIANCE", held=None)
    tender.evaluated(2)
    send_tender_email(tender.id, store)
    assert sorted(m.to[0] for m in sent()[2:]) == [
        "bc@example.invalid",
        "bm@example.invalid",
    ]


def test_the_ledger_knows_the_last_version_that_was_told(store: ObjectStore) -> None:
    tender = Finished(store)
    send_tender_email(tender.id, store)
    updated(tender)
    send_tender_email(tender.id, store)
    ledger = ProcessingLedger.objects.get(tender=tender.row)
    assert ledger.last_notified_pack_version == 2


def test_a_cancelled_tender_gets_one_short_reply(store: ObjectStore) -> None:
    tender = Finished(store)
    send_tender_email(tender.id, store)
    tender.queued("CANCELLED", 1)
    assert send_tender_email(tender.id, store) is Sent.SENT
    assert send_tender_email(tender.id, store) is Sent.NOTHING
    first, cancelled = sent()
    assert cancelled.subject == f"CANCELLED: [TenderScout] {REF} | {TITLE}"
    assert header(cancelled, "In-Reply-To") == header(first, "Message-ID")
    assert attached(cancelled) == {}
    assert len(rows("TENDER_CANCELLED_EMAIL")) == 1


def test_a_cancelled_tender_nobody_was_told_of_is_not_mentioned(
    store: ObjectStore,
) -> None:
    tender = Finished(store)
    tender.queued("CANCELLED", 1)
    assert send_tender_email(tender.id, store) is Sent.NOTHING
    assert sent() == []
