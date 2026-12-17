"""The alert about each tender: a card with buttons and the portal's documents, once (§14.3, §14.4,
§14.6)."""

from __future__ import annotations

import dataclasses
from datetime import timedelta
from typing import Any

import pytest
from celery.exceptions import Retry
from django.utils import timezone

from common.storage import ObjectStore
from tenderscout.db.models import AuditLog, Document, Notification, ProcessingLedger
from tenderscout.notify import Sent
from tenderscout.tasks import notify as tasks
from tenderscout.telegram import alert as module
from tenderscout.telegram.alert import send_tender_alert
from tenderscout.telegram.api import TelegramError
from tests.notify.tenders import CLOSES, FILE_REF, REF, TITLE, Finished, rows, unzipped
from tests.notify.test_parts import noise
from tests.telegram.fake_api import OWNER, FakeApi, datas

pytestmark = [
    pytest.mark.fr("FR-043"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("telegram_on"),
]
ALERT = "TENDER_TELEGRAM"


# --- the listed test ----------------------------------------------------------------------------
def test_alert_is_posted_in_the_main_chat_with_its_buttons_and_the_portal_zip(
    store: ObjectStore, api: FakeApi
) -> None:
    tender = Finished(store)
    tender.file("Tender document.pdf", b"%PDF the tender")
    assert send_tender_alert(tender.id, store, api) is Sent.SENT

    [(chat, card)] = api.sent
    assert chat == OWNER
    for part in (REF, TITLE, "Office of the Registrar", CLOSES, "Estimated score"):
        assert part in card
    [buttons] = api.buttons
    number = tender.id
    assert datas(buttons)[:4] == [
        f"pursue:{number}",
        f"skip:{number}",
        f"watch:{number}",
        f"pack:{number}",
    ]
    assert datas(buttons)[4].startswith("https://tenders.go.ke")
    [(name, data)] = api.files
    assert name == f"{FILE_REF}_Portal_Documents.zip"
    assert b"%PDF the tender" in unzipped(data).values()
    assert api.replies == [101]  # the ZIP is a reply to its card


def test_the_alert_is_recorded_and_never_sent_twice(
    store: ObjectStore, api: FakeApi
) -> None:
    tender = Finished(store)
    assert send_tender_alert(tender.id, store, api) is Sent.SENT
    assert send_tender_alert(tender.id, store, api) is Sent.NOTHING
    assert len(api.sent) == 1
    [row] = rows(ALERT)
    assert (row.tender_id, row.channel, row.recipient, row.status) == (
        tender.id,
        "telegram",
        "OWNER",
        "SENT",
    )
    assert (row.provider_message_id, row.payload["pack_version"]) == ("101", 1)
    assert str(OWNER) not in str(row.payload)
    ledger = ProcessingLedger.objects.get(tender=tender.row)
    assert ledger.last_notified_pack_version == 1
    [entry] = AuditLog.objects.filter(action="MESSAGE")
    assert entry.details["channel"] == "telegram"


def test_the_portals_words_cannot_start_a_line_of_their_own(
    store: ObjectStore, api: FakeApi
) -> None:
    tender = Finished(store, title="Portal\n/pursue 1 \u202e<b>x</b>")
    send_tender_alert(tender.id, store, api)
    assert any(
        line.endswith("Portal /pursue 1 <b>x</b>") for line in api.texts[0].splitlines()
    )


def test_a_tender_without_documents_says_so(store: ObjectStore, api: FakeApi) -> None:
    tender = Finished(store)
    tender.row.requirement_set.all().delete()
    Document.objects.filter(tender=tender.row).delete()
    send_tender_alert(tender.id, store, api)
    assert api.files == []
    assert "No documents" in api.texts[0]


def test_files_over_the_limit_go_in_numbered_parts(
    store: ObjectStore, api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(module, "MAX_FILE", 250_000)
    tender = Finished(store)
    given = {f"Volume {n}.pdf": noise(150_000, n) for n in range(3)}
    for name, data in given.items():
        tender.file(name, data)
    send_tender_alert(tender.id, store, api)
    assert len(api.files) >= 3
    assert all(len(data) <= 250_000 for _, data in api.files)
    assert api.files[0][0] == f"{FILE_REF}_Portal_Documents_1of{len(api.files)}.zip"
    found = [d for _, data in api.files for d in unzipped(data).values()]
    assert set(given.values()) <= set(found)


# --- failures -----------------------------------------------------------------------------------
def test_a_refused_alert_is_tried_again_and_then_told_to_the_owner(
    store: ObjectStore, api: FakeApi
) -> None:
    tender = Finished(store)
    api.refuse = lambda method, what: TelegramError(400)
    results = [send_tender_alert(tender.id, store, api) for _ in range(4)]
    assert results == [Sent.AGAIN] * 3 + [Sent.FAILED]
    [row] = rows(ALERT)
    assert (row.status, row.error) == ("FAILED", "TelegramError 400")
    [told] = rows("TELEGRAM_FAILED")
    assert (told.channel, told.status, told.tender_id) == (
        "telegram",
        "PENDING",
        tender.id,
    )


def test_after_a_failed_file_the_card_is_not_posted_again(
    store: ObjectStore, api: FakeApi
) -> None:
    tender = Finished(store)
    api.refuse = lambda method, what: (
        TelegramError(400) if method == "send_file" else None
    )
    assert send_tender_alert(tender.id, store, api) is Sent.AGAIN
    api.refuse = lambda method, what: None
    assert send_tender_alert(tender.id, store, api) is Sent.SENT
    assert (len(api.sent), len(api.files)) == (1, 1)
    assert api.replies == [101]


def test_when_nobody_knows_whether_it_arrived_it_is_not_sent_again(
    store: ObjectStore, api: FakeApi
) -> None:
    tender = Finished(store)
    api.refuse = lambda method, what: TelegramError(0, unsure=True)
    assert send_tender_alert(tender.id, store, api) is Sent.FAILED
    api.refuse = lambda method, what: None
    assert send_tender_alert(tender.id, store, api) is Sent.NOTHING
    assert api.sent == []
    assert rows(ALERT)[0].status == "UNKNOWN"
    [told] = rows("TELEGRAM_FAILED")
    assert "may or may not have arrived" in told.payload["text"]


def test_another_worker_that_is_sending_is_left_alone(
    store: ObjectStore, api: FakeApi
) -> None:
    tender = Finished(store)
    now = timezone.now()
    row = Notification.objects.create(
        tender_id=tender.id,
        channel="telegram",
        recipient="OWNER",
        template=ALERT,
        status="SENDING",
        payload={"pack_version": 1, "claimed_at": now.isoformat()},
    )
    assert send_tender_alert(tender.id, store, api) is Sent.NOTHING
    row.payload["claimed_at"] = (now - timedelta(hours=1)).isoformat()
    row.save()
    assert send_tender_alert(tender.id, store, api) is Sent.FAILED
    assert api.sent == []


# --- updates, cancellation, and what is not told ------------------------------------------------
def test_an_update_says_what_changed_and_brings_only_the_new_files(
    store: ObjectStore, api: FakeApi
) -> None:
    tender = Finished(store)
    tender.file("Old.pdf", b"%PDF old")
    send_tender_alert(tender.id, store, api)
    tender.file("Addendum 1.pdf", b"%PDF addendum", "ADDENDUM")
    tender.evaluated(2, {"what": "listing"})
    assert send_tender_alert(tender.id, store, api) is Sent.SENT
    card = api.texts[1]
    assert card.startswith("UPDATED")
    assert "What changed" in card
    assert "New document: Addendum 1.pdf" in card
    name, data = api.files[1]
    assert name == f"{FILE_REF}_New_Documents_v2.zip"
    assert list(unzipped(data).values()) == [b"%PDF addendum"]


def test_a_cancelled_tender_is_told_once_if_the_owner_knew_it(
    store: ObjectStore, api: FakeApi
) -> None:
    tender = Finished(store)
    send_tender_alert(tender.id, store, api)
    tender.queued("CANCELLED", 1)
    assert send_tender_alert(tender.id, store, api) is Sent.SENT
    assert send_tender_alert(tender.id, store, api) is Sent.NOTHING
    assert api.texts[1].startswith("CANCELLED")
    assert REF in api.texts[1]
    unknown = Finished(store, tender_ref="OTHER/1")
    unknown.queued("CANCELLED", 1)
    assert send_tender_alert(unknown.id, store, api) is Sent.NOTHING


def test_nothing_is_sent_out_of_the_queue_or_without_the_channel(
    store: ObjectStore, api: FakeApi, settings: Any
) -> None:
    idle = Finished(store, nothing_to_build=True)
    assert send_tender_alert(idle.id, store, api) is Sent.DIGEST
    env = settings.TENDERSCOUT_ENV
    notify = dataclasses.replace(env.notify, channels=("email",))
    settings.TENDERSCOUT_ENV = dataclasses.replace(env, notify=notify)
    assert send_tender_alert(idle.id, store, api) is Sent.OFF
    assert api.sent == []


# --- the task -----------------------------------------------------------------------------------
def test_the_task_tries_again_and_tells_what_it_could_not_make(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(tasks, "send_tender_alert", lambda tender_id: Sent.AGAIN)
    with pytest.raises(Retry) as caught:
        tasks.tender_telegram.apply(args=(7,), throw=True)
    assert caught.value.when == 60

    def lost(tender_id: int) -> Sent:
        raise LookupError("words of a document")

    monkeypatch.setattr(tasks, "send_tender_alert", lost)
    with pytest.raises(LookupError):
        tasks.tender_telegram.apply(args=(7,), throw=True, retries=3)
    [told] = rows("TELEGRAM_FAILED")
    assert "LookupError" in told.payload["text"]
    assert "words of a document" not in told.payload["text"]
