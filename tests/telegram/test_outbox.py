"""The messages other parts of the bot leave for the owner in `notification` (§14.4, §17.2)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from django.utils import timezone

from tenderscout.db.models import AuditLog, Notification
from tenderscout.notify.delivery import MAX_ATTEMPTS
from tenderscout.telegram.api import TelegramError
from tenderscout.telegram.outbox import PER_ROUND, deliver_waiting
from tests.db.factories import make_tender
from tests.telegram.fake_api import OWNER, FakeApi

pytestmark = [pytest.mark.fr("FR-043"), pytest.mark.django_db]


def waiting(template: str = "llm_paused", **values: Any) -> Notification:
    defaults = {
        "channel": "telegram",
        "status": "PENDING",
        "payload": {"text": "Claude usage limit reached."},
    }
    row: Notification = Notification.objects.create(
        template=template, **(defaults | values)
    )
    return row


def test_each_message_is_sent_once_and_settled(api: FakeApi) -> None:
    row = waiting()
    waiting(channel="email")
    waiting("UPDATED", channel=None)
    waiting("TENDER_TELEGRAM")  # its own task sends it
    deliver_waiting(api, OWNER)
    deliver_waiting(api, OWNER)
    assert api.sent == [(OWNER, "Claude usage limit reached.")]
    row.refresh_from_db()
    assert (row.status, row.provider_message_id) == ("SENT", "101")
    assert row.sent_at is not None
    [entry] = AuditLog.objects.filter(action="MESSAGE")
    assert entry.entity_id == str(row.pk)


def test_messages_without_a_text_of_their_own_are_put_in_words(api: FakeApi) -> None:
    waiting("portal_halted", payload={"portal": "EGP", "reason": "HTTP 403"})
    waiting(
        "portal_schema_drift",
        payload={"portal": "PPIP", "count": 3, "places": ["tender.close_at"]},
    )
    waiting("something_new", payload={"detail": "kept back"})
    deliver_waiting(api, OWNER)
    halted, drift, new = api.texts
    assert "e-GP" in halted
    assert "HTTP 403" in halted
    assert "3 records" in drift
    assert "tender.close_at" in drift
    assert "something_new" in new
    assert "kept back" not in new


def test_a_failed_email_names_its_tender(api: FakeApi) -> None:
    tender = make_tender(title="IPPMS upgrade", tender_ref="ORPP/2")
    text = "The e-mail to 1 person was refused 4 times."
    waiting("EMAIL_FAILED", tender_id=tender.pk, payload={"text": text})
    waiting("EMAIL_FAILED", tender_id=tender.pk + 1, payload={"text": text})
    deliver_waiting(api, OWNER)
    assert api.texts[0] == f"ORPP/2 | IPPMS upgrade\n{text}"
    assert api.texts[1] == text  # the tender is gone


def test_a_refused_message_waits_and_does_not_stop_the_others(api: FakeApi) -> None:
    bad, good = waiting(payload={"text": "bad"}), waiting()
    api.refuse = lambda method, text: TelegramError(400) if text == "bad" else None
    deliver_waiting(api, OWNER)
    deliver_waiting(api, OWNER)  # too early for another try
    bad.refresh_from_db()
    good.refresh_from_db()
    assert (bad.status, bad.error) == ("PENDING", "TelegramError 400")
    assert bad.payload["attempts"] == 1
    assert good.status == "SENT"
    for _ in range(MAX_ATTEMPTS - 1):
        bad.payload["not_before"] = (timezone.now() - timedelta(minutes=1)).isoformat()
        bad.save()
        deliver_waiting(api, OWNER)
        bad.refresh_from_db()
    assert bad.status == "FAILED"


def test_a_message_that_may_have_arrived_is_not_sent_again(api: FakeApi) -> None:
    row = waiting()
    api.refuse = lambda method, text: TelegramError(0, unsure=True)
    deliver_waiting(api, OWNER)
    row.refresh_from_db()
    assert row.status == "UNKNOWN"
    old = timezone.now() - timedelta(hours=1)
    cut_off = waiting(
        status="SENDING", payload={"text": "x", "claimed_at": old.isoformat()}
    )
    api.refuse = lambda method, text: None
    deliver_waiting(api, OWNER)
    cut_off.refresh_from_db()
    assert cut_off.status == "UNKNOWN"
    assert api.sent == []


def test_a_wrong_token_loses_no_message(api: FakeApi) -> None:
    row = waiting()
    api.refuse = lambda method, text: TelegramError(401)
    with pytest.raises(TelegramError):
        deliver_waiting(api, OWNER)
    row.refresh_from_db()
    assert row.status == "PENDING"
    assert "attempts" not in row.payload


def test_a_backlog_is_sent_in_rounds(api: FakeApi) -> None:
    for _ in range(PER_ROUND + 1):
        waiting()
    deliver_waiting(api, OWNER)
    assert len(api.sent) == PER_ROUND
    deliver_waiting(api, OWNER)
    assert len(api.sent) == PER_ROUND + 1
