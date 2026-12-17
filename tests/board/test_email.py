"""The last e-mail of the night (§14.7)."""

from __future__ import annotations

import dataclasses
import smtplib
from typing import Any

import pytest
from django.core.mail.backends.locmem import EmailBackend

from common.storage import ObjectStore, StorageError
from tenderscout.board import send_board
from tenderscout.db.models import AuditLog, Notification, TenderSource
from tenderscout.notify.delivery import Sent
from tenderscout.portals.by_hand import add_intake
from tests.board.nights import (
    EMAIL,
    at,
    boards,
    both_read,
    decided,
    finished,
    found,
    scored,
)
from tests.notify.conftest import TEAM, Configure
from tests.notify.tenders import attached, html, sent
from tests.telegram.fake_api import FakeApi

pytestmark = [
    pytest.mark.fr("FR-044"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("both_on", "clock"),
]


def test_subject_body_and_attachments(store: ObjectStore, api: FakeApi) -> None:
    both_read()
    soon = finished(
        "ORPP/2", "2026-12-21 11:00", entity="Registrar", title="IPPMS <upgrade>"
    )
    scored(soon, 84)
    decided(soon, "PURSUE")
    finished("CBK/1", "2027-01-14 10:00")
    decided(finished("SKIPPED/1", "2027-01-15 10:00"), "SKIP")
    finished("REG/1", "2027-01-20 10:00", is_registration_call=True)
    found("MAYBE/1", None, is_software=None, software_confidence=0.5)
    assert send_board(store, api)

    [message] = sent()
    assert message.subject == (
        "[TenderScout] Deadline Board — Thu 17 Dec 2026 — 2 open tenders,"
        " next closes Mon 21 Dec 11:00"
    )
    assert message.to == [TEAM]
    body = html(message)
    places = [
        body.index(words)
        for words in (
            "Supplier registration calls open",
            "REG/1",
            "Closes in 4 to 7 days",
            "ORPP/2",
            "Closes later",
            "CBK/1",
            "Best chances",
            "SKIPPED/1",
        )
    ]
    assert places == sorted(places)
    assert "Holiday before closing: deliver/submit early" in body
    assert "MAYBE/1" in body
    assert "<strong>IPPMS &lt;upgrade&gt;</strong>" in body  # pursued: in bold
    assert "ORPP/2" in message.body  # the plain text part
    files = attached(message)
    assert set(files) == {
        "Deadline_Board_2026-12-17.xlsx",
        "TenderScout_Deadlines.ics",
    }
    for name, data in files.items():
        assert store.get(f"boards/2026-12-17/{name}") == data


def test_a_tender_that_came_by_hand_says_so_in_every_channel(
    store: ObjectStore, api: FakeApi
) -> None:
    both_read()
    tender = finished("HAND", "2027-01-14 10:00")
    source = TenderSource(tender=tender, portal="EGP", portal_key="41495")
    add_intake(source, "bid-manager", ["a" * 64])
    source.save()
    assert send_board(store, api)
    assert "ADDED BY HAND" in html(sent()[0])
    assert "Files supplied by bid-manager" in html(sent()[0])
    assert "ADDED BY HAND" in api.texts[0]


def test_only_the_roles_that_want_the_board_get_it(
    settings: Any, store: ObjectStore, api: FakeApi, mail_on: Configure
) -> None:
    mail_on(
        channels=("email",),
        BID_MANAGER=["bm@example.invalid"],
        BID_CONTRIBUTOR=["bc@example.invalid"],
    )
    config = settings.TENDERSCOUT_CONFIG
    recipients = config.settings.recipients
    contributor = recipients.roles["BID_CONTRIBUTOR"]
    off = contributor.model_copy(update={"deadline_board": False})
    roles = recipients.roles | {"BID_CONTRIBUTOR": off}
    fewer = recipients.model_copy(update={"roles": roles})
    changed = config.settings.model_copy(update={"recipients": fewer})
    settings.TENDERSCOUT_CONFIG = dataclasses.replace(config, settings=changed)
    both_read()
    assert send_board(store, api) == {"email": Sent.SENT}
    assert [m.to for m in sent()] == [["bm@example.invalid"]]


def test_what_failed_is_tried_again_for_that_person_only(
    store: ObjectStore,
    api: FakeApi,
    mail_on: Configure,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mail_on("a@example.invalid", "b@example.invalid", channels=("email",))
    both_read()
    real = EmailBackend.send_messages

    def refuse_b(self: Any, messages: Any) -> int:
        if messages[0].to == ["b@example.invalid"]:
            raise smtplib.SMTPServerDisconnected("gone")
        return int(real(self, messages) or 0)

    with monkeypatch.context() as down:
        down.setattr(EmailBackend, "send_messages", refuse_b)
        assert send_board(store, api) == {"email": Sent.AGAIN}
    assert send_board(store, api) == {"email": Sent.SENT}
    assert [m.to for m in sent()] == [["a@example.invalid"], ["b@example.invalid"]]
    assert send_board(store, api) is None


def test_after_the_last_try_the_owner_is_told_once(
    store: ObjectStore,
    api: FakeApi,
    mail_on: Configure,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mail_on(channels=("email",))
    both_read()

    def refuse(*_: object) -> int:
        raise smtplib.SMTPServerDisconnected("gone")

    monkeypatch.setattr(EmailBackend, "send_messages", refuse)
    results = [send_board(store, api) for _ in range(5)]
    again = {"email": Sent.AGAIN}
    assert results == [again, again, again, {"email": Sent.FAILED}, None]
    assert [row.status for row in boards()] == ["FAILED"]
    [alert] = Notification.objects.filter(template="EMAIL_FAILED")
    assert alert.tender_id is None
    assert alert.payload["text"] == (
        "Deadline Board: the e-mail to 1 person was refused 4 times."
    )


def test_the_board_goes_out_without_object_storage(
    store: ObjectStore, api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    def down(*_: object) -> None:
        raise StorageError("cannot reach S3_ENDPOINT")

    monkeypatch.setattr(store, "put", down)
    both_read()
    assert send_board(store, api) == {"email": Sent.SENT, "telegram": Sent.SENT}
    assert len(attached(sent()[0])) == 2


def test_the_row_and_the_audit_log_name_the_night(
    store: ObjectStore, api: FakeApi
) -> None:
    tender = finished("A", "2027-01-14 10:00")
    both_read()
    assert send_board(store, api)
    [row] = boards()
    assert (row.tender_id, row.status, row.recipient) == (None, "SENT", TEAM)
    assert row.payload["night"] == "2026-12-17"
    closing = at("2027-01-14 10:00").isoformat()
    assert row.payload["closings"] == {str(tender.pk): closing}
    [entry] = AuditLog.objects.filter(action="MESSAGE", entity_id=str(row.pk))
    assert entry.details["night"] == "2026-12-17"
    assert entry.details["template"] == EMAIL
