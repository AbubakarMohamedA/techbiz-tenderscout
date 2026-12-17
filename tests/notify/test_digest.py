"""Tenders with nothing to build: one line in a short digest instead of a full e-mail (§9.3.1)."""

from __future__ import annotations

import smtplib
from datetime import timedelta

import pytest
from django.core.mail.backends.locmem import EmailBackend
from django.utils import timezone

from common.storage import ObjectStore
from tenderscout.db.models import Notification
from tenderscout.notify import Sent, send_digest, send_tender_email
from tenderscout.tasks import notify as tasks
from tenderscout.triage import triage_tender
from tests.notify.conftest import TEAM, Configure
from tests.notify.tenders import Finished, html, rows, sent

pytestmark = [
    pytest.mark.fr("FR-032"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("mail_on"),
]


def triaged(store: ObjectStore, title: str, **values: str) -> Finished:
    tender = Finished(store, title=title, **values)
    triage_tender(tender.id)
    return tender


def test_nothing_to_build_goes_to_the_digest_with_its_reason(
    store: ObjectStore,
) -> None:
    licences = triaged(store, "Renewal of antivirus licences for three years")
    direct = triaged(store, "Upgrade of the land system", method_code="DIRECT")
    build = triaged(store, "Development of a mobile app for county revenue")
    assert send_tender_email(licences.id, store) is Sent.DIGEST
    assert send_tender_email(direct.id, store) is Sent.DIGEST
    assert sent() == []

    assert send_digest() is Sent.SENT
    [message] = sent()
    assert message.subject == "[TenderScout] 2 tenders with nothing to build"
    assert message.to == [TEAM]
    body = html(message)
    assert licences.row.title in body
    assert "Nothing to build: licences only" in body
    assert "Direct procurement: nothing to bid." in body
    assert "Thu 16 Jan 2031 11:00" in body
    assert f"ID {licences.id}" in body  # for /promote-like commands and search
    assert build.row.title not in body
    assert message.attachments == []


def test_a_tender_is_in_one_digest_only(store: ObjectStore) -> None:
    triaged(store, "Renewal of antivirus licences for three years")
    send_digest()
    assert send_digest() is Sent.NOTHING
    later = triaged(store, "Support and maintenance of the payroll system")
    send_digest()
    assert len(sent()) == 2
    assert sent()[1].subject == "[TenderScout] 1 tender with nothing to build"
    assert "payroll" in html(sent()[1])
    assert "antivirus" not in html(sent()[1])
    assert [r.tender_id for r in rows("NOTHING_TO_BUILD_DIGEST")][-1] == later.id


def test_only_who_gets_every_verdict_gets_the_digest(
    store: ObjectStore, mail_on: Configure
) -> None:
    mail_on(BID_MANAGER=["bm@example.invalid"], BID_CONTRIBUTOR=["bc@example.invalid"])
    triaged(store, "Renewal of antivirus licences for three years")
    send_digest()
    assert [m.to for m in sent()] == [["bm@example.invalid"]]


def test_a_digest_that_fails_is_sent_the_next_time(
    store: ObjectStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    triaged(store, "Renewal of antivirus licences for three years")

    def refuse(*_: object) -> int:
        raise smtplib.SMTPServerDisconnected("gone")

    with monkeypatch.context() as down:
        down.setattr(EmailBackend, "send_messages", refuse)
        assert send_digest() is Sent.AGAIN
    assert send_digest() is Sent.SENT
    assert len(sent()) == 1


def test_an_interrupted_digest_does_not_hold_up_the_next_one(
    store: ObjectStore,
) -> None:
    """The worker died while sending it, and other tenders came since."""
    old = triaged(store, "Renewal of antivirus licences for three years")
    claimed = timezone.now() - timedelta(hours=1)
    Notification.objects.create(
        tender_id=old.id,
        channel="email",
        recipient=TEAM,
        template="NOTHING_TO_BUILD_DIGEST",
        status="SENDING",
        payload={"pack_version": 1, "claimed_at": claimed.isoformat()},
    )
    later = triaged(store, "Support and maintenance of the payroll system")
    assert send_digest() is Sent.FAILED  # the old one, which the owner is told
    [message] = sent()
    assert "payroll" in html(message)
    assert "antivirus" not in html(message)
    assert [(r.tender_id, r.status) for r in rows("NOTHING_TO_BUILD_DIGEST")] == [
        (old.id, "UNKNOWN"),
        (later.id, "SENT"),
    ]
    assert [r.tender_id for r in rows("EMAIL_FAILED")] == [old.id]
    assert send_digest() is Sent.NOTHING


def test_the_weekly_digest_sends_it(store: ObjectStore) -> None:
    triaged(store, "Renewal of antivirus licences for three years")
    tasks.weekly_digest.apply(throw=True)
    assert len(sent()) == 1


def test_no_digest_while_the_channel_is_off(
    store: ObjectStore, mail_on: Configure
) -> None:
    mail_on(channels=())
    triaged(store, "Renewal of antivirus licences for three years")
    assert send_digest() is Sent.OFF
    assert sent() == []
