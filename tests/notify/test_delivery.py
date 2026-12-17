"""Nothing is sent twice, and what fails is tried again and then told to the owner (§14.4)."""

from __future__ import annotations

import smtplib
from datetime import timedelta
from typing import Any

import pytest
from celery.exceptions import Retry
from django.core.mail.backends.locmem import EmailBackend
from django.db import connection, transaction
from django.utils import timezone

from common.storage import ObjectNotFoundError, ObjectStore
from tenderscout.db.models import AuditLog, Notification, ProcessingLedger
from tenderscout.notify import Sent, send_tender_email
from tenderscout.tasks import notify as tasks
from tests.notify.conftest import TEAM, Configure
from tests.notify.tenders import Finished, header, rows, sent
from tests.notify.test_parts import noise

pytestmark = [
    pytest.mark.fr("FR-032"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("mail_on"),
]
OTHER = "other@example.invalid"


class Server:
    """Refuses the messages for which `refuse` is true; the others arrive in the outbox."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.refuse: Any = lambda message: False
        deliver = EmailBackend.send_messages

        def send_messages(backend: Any, messages: list[Any]) -> int:
            if any(self.refuse(message) for message in messages):
                raise smtplib.SMTPDataError(451, b"try later, other@example.invalid")
            return int(deliver(backend, messages))

        monkeypatch.setattr(EmailBackend, "send_messages", send_messages)


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> Server:
    return Server(monkeypatch)


def test_the_same_version_is_never_sent_twice_to_anyone(
    store: ObjectStore, mail_on: Configure
) -> None:
    mail_on(TEAM, OTHER)
    tender = Finished(store)
    assert send_tender_email(tender.id, store) is Sent.SENT
    assert send_tender_email(tender.id, store) is Sent.NOTHING
    assert [m.to for m in sent()] == [[TEAM], [OTHER]]
    assert len({header(m, "Message-ID") for m in sent()}) == 1  # the same e-mail
    for row, address in zip(rows(), (TEAM, OTHER), strict=True):
        assert (row.tender_id, row.channel, row.recipient) == (
            tender.id,
            "email",
            address,
        )
        assert row.status == "SENT"
        assert row.sent_at is not None
        assert row.payload["pack_version"] == 1
        assert row.provider_message_id == header(sent()[0], "Message-ID")


def test_an_address_listed_twice_gets_one_email(
    store: ObjectStore, mail_on: Configure
) -> None:
    mail_on(BID_MANAGER=[TEAM], BID_CONTRIBUTOR=[TEAM.upper(), OTHER])
    send_tender_email(Finished(store).id, store)
    assert len(sent()) == 2


def test_only_who_was_missed_gets_it_again(
    store: ObjectStore, mail_on: Configure, server: Server
) -> None:
    mail_on(TEAM, OTHER)
    tender = Finished(store)
    server.refuse = lambda message: message.to == [TEAM]
    assert send_tender_email(tender.id, store) is Sent.AGAIN
    assert [row.status for row in rows()] == ["PENDING", "SENT"]  # the other one went
    assert rows()[0].error == "SMTPDataError 451"  # never the server's own words
    server.refuse = lambda message: False
    assert send_tender_email(tender.id, store) is Sent.SENT
    assert [m.to for m in sent()] == [[OTHER], [TEAM]]
    assert [(row.status, row.error) for row in rows()] == [("SENT", None)] * 2


def test_only_the_missing_parts_are_sent_again(
    store: ObjectStore, mail_on: Configure, server: Server
) -> None:
    mail_on(max_mb=1)
    tender = Finished(store)
    for number in range(3):
        tender.file(f"Volume {number}.pdf", noise(600_000, number))
    server.refuse = lambda message: "Part 3 of" in message.subject
    assert send_tender_email(tender.id, store) is Sent.AGAIN
    before = [m.subject for m in sent()]
    assert len(before) == 2
    server.refuse = lambda message: False
    assert send_tender_email(tender.id, store) is Sent.SENT
    after = [m.subject for m in sent()]
    assert after[:2] == before
    assert len(after) == len(set(after)) >= 3


def test_parts_start_again_when_the_files_are_not_the_same(
    store: ObjectStore, mail_on: Configure, server: Server
) -> None:
    """Going on with part 3 of another split would lose a document."""
    mail_on(max_mb=1)
    tender = Finished(store)
    for number in range(3):
        tender.file(f"Volume {number}.pdf", noise(600_000, number))
    server.refuse = lambda message: "Part 3 of" in message.subject
    assert send_tender_email(tender.id, store) is Sent.AGAIN
    tender.file("Late.pdf", noise(600_000, 9))
    server.refuse = lambda message: False
    send_tender_email(tender.id, store)
    assert len(sent()) == 2 + 4


def test_after_three_retries_the_owner_is_told_once(
    store: ObjectStore, mail_on: Configure, server: Server
) -> None:
    mail_on(TEAM, OTHER)
    tender = Finished(store)
    server.refuse = lambda message: True
    results = [send_tender_email(tender.id, store) for _ in range(4)]
    assert results == [Sent.AGAIN] * 3 + [Sent.FAILED]
    assert [row.status for row in rows()] == ["FAILED"] * 2
    [alert] = rows("EMAIL_FAILED")
    assert (alert.channel, alert.recipient, alert.status) == (
        "telegram",
        "OWNER",
        "PENDING",
    )
    assert "2 people" in alert.payload["text"]
    assert TEAM not in str(alert.payload)
    ledger = ProcessingLedger.objects.get(tender=tender.row)
    assert ledger.last_notified_pack_version is None


def test_an_interrupted_email_is_not_sent_again_but_told(store: ObjectStore) -> None:
    """The worker died while sending: it may have arrived, so a person has to look."""
    tender = Finished(store)
    claimed = {"pack_version": 1, "claimed_at": timezone.now().isoformat()}
    row = Notification.objects.create(
        tender_id=tender.id,
        channel="email",
        recipient=TEAM,
        template="TENDER_EMAIL",
        status="SENDING",
        payload=claimed,
    )
    assert send_tender_email(tender.id, store) is Sent.NOTHING  # another worker has it
    assert rows("EMAIL_FAILED") == []
    old = timezone.now() - timedelta(hours=1)
    row.payload["claimed_at"] = old.isoformat()
    row.save()
    assert send_tender_email(tender.id, store) is Sent.FAILED
    assert send_tender_email(tender.id, store) is Sent.NOTHING
    assert sent() == []
    assert rows()[0].status == "UNKNOWN"
    [alert] = rows("EMAIL_FAILED")
    assert "may or may not have arrived" in alert.payload["text"]


def test_no_email_is_sent_inside_a_database_transaction(
    store: ObjectStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A rollback after it would forget that it was sent."""
    depth = len(connection.savepoint_ids)
    seen = []
    deliver = EmailBackend.send_messages

    def send_messages(backend: Any, messages: list[Any]) -> int:
        seen.append(len(connection.savepoint_ids) - depth)
        return int(deliver(backend, messages))

    monkeypatch.setattr(EmailBackend, "send_messages", send_messages)
    send_tender_email(Finished(store).id, store)
    assert seen == [0]
    assert transaction.get_connection().in_atomic_block  # only the test's own


def test_each_email_is_in_the_audit_log_without_its_address(store: ObjectStore) -> None:
    tender = Finished(store)
    send_tender_email(tender.id, store)
    [entry] = AuditLog.objects.filter(action="MESSAGE")
    assert (entry.entity, entry.entity_id) == ("notification", str(rows()[0].pk))
    assert entry.details == {
        "channel": "email",
        "template": "TENDER_EMAIL",
        "pack_version": 1,
        "parts": 1,
        "tender_id": tender.id,
    }


# --- the task -----------------------------------------------------------------------------------
def test_the_task_tries_again_later(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tasks, "send_tender_email", lambda tender_id: Sent.AGAIN)
    with pytest.raises(Retry) as caught:
        tasks.tender_email.apply(args=(7,), throw=True)
    assert caught.value.when == 60


def test_an_email_that_cannot_be_made_is_told_after_the_last_try(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def lost(tender_id: int) -> Sent:
        raise ObjectNotFoundError("no object docs/x.pdf")

    monkeypatch.setattr(tasks, "send_tender_email", lost)
    with pytest.raises(Retry):
        tasks.tender_email.apply(args=(7,), throw=True)
    assert rows("EMAIL_FAILED") == []
    with pytest.raises(ObjectNotFoundError):
        tasks.tender_email.apply(args=(7,), throw=True, retries=3)
    [alert] = rows("EMAIL_FAILED")
    assert alert.tender_id == 7
    assert "ObjectNotFoundError" in alert.payload["text"]


def test_the_task_is_done_when_the_email_is_sent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked = []
    monkeypatch.setattr(
        tasks, "send_tender_email", lambda tender_id: asked.append(tender_id)
    )
    tasks.tender_email.apply(args=(7,), throw=True)
    assert asked == [7]
