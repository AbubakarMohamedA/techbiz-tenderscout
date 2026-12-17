"""The job that looks every five minutes whether the board can go (§8.1, §14.7)."""

from __future__ import annotations

import pytest
from django.conf import settings

from common.storage import ObjectStore
from config.celery import app
from tenderscout.board import send as send_module
from tenderscout.db.models import Notification
from tenderscout.tasks import notify as tasks
from tests.board.nights import boards, both_read, finished
from tests.notify.tenders import sent
from tests.telegram.fake_api import FakeApi

pytestmark = [
    pytest.mark.fr("FR-044"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("both_on", "clock"),
]


@pytest.fixture(autouse=True)
def _services(
    store: ObjectStore, api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(send_module, "object_store_from_settings", lambda: store)
    monkeypatch.setattr(send_module, "TelegramApi", lambda token: api)


def test_beat_looks_every_five_minutes() -> None:
    entry = settings.CELERY_BEAT_SCHEDULE["deadline-board"]
    assert entry["task"] == "notify.deadline_board"
    assert entry["schedule"].minute == set(range(0, 60, 5))
    assert entry["options"]["expires"] <= 300
    app.loader.import_default_modules()
    assert entry["task"] in app.tasks


def test_the_task_sends_the_board_once() -> None:
    tasks.deadline_board.apply(throw=True)
    assert sent() == []
    both_read()
    tasks.deadline_board.apply(throw=True)
    tasks.deadline_board.apply(throw=True)
    assert len(sent()) == 1


def test_one_channel_that_breaks_does_not_stop_the_other(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    both_read()

    def broken(*_: object) -> None:
        raise ValueError("words of a document")

    monkeypatch.setattr(send_module, "board_email", broken)
    tasks.deadline_board.apply(throw=True)
    tasks.deadline_board.apply(throw=True)
    assert len(api.sent) == 1
    assert boards() == []
    [alert] = Notification.objects.filter(template="EMAIL_FAILED")  # told once
    assert alert.payload["text"] == (
        "Deadline Board: the e-mail could not be made (ValueError)."
    )


def test_a_board_that_cannot_be_read_is_told_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    both_read()
    finished("A", "2027-01-14 10:00")

    def broken(*_: object, **__: object) -> None:
        raise LookupError("words of a document")

    with monkeypatch.context() as down:
        down.setattr(send_module, "read_board", broken)
        for _ in range(2):
            with pytest.raises(LookupError):
                tasks.deadline_board.apply(throw=True)
    [alert] = Notification.objects.filter(payload__night="2026-12-17")
    assert alert.payload["text"] == (
        "Deadline Board: it could not be made (LookupError)."
    )
    tasks.deadline_board.apply(throw=True)  # it works again: the board still goes
    assert len(sent()) == 1
