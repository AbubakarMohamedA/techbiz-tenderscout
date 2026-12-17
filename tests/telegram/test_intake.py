"""`/intake`: files sent to the bot go to the e-GP manual intake of FR-080 (§3.1.1)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest

from common.storage import ObjectStore, StorageError
from tenderscout.db.models import Document, Tender, TenderSource
from tenderscout.portals.by_hand import manual_mark
from tenderscout.portals.egp.manual import Intake, IntakeResult
from tenderscout.telegram import intake as module
from tenderscout.telegram.bot import Bot
from tests.telegram.fake_api import OWNER, STRANGER, FakeApi, gave, said

pytestmark = [
    pytest.mark.fr("FR-043"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("redis_client"),
]
REF = "NIRA/913/0463/2026-27"
NOTICE, PACK = "Tender Notice.pdf", "document-41495.zip"

type Send = Callable[..., list[str]]


@pytest.fixture
def send(
    api: FakeApi, store: ObjectStore, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Send:
    """Gives the bot these updates and returns its answers to them."""
    monkeypatch.setattr(module, "object_store_from_settings", lambda: store)
    api.uploads = {NOTICE: b"%PDF notice", PACK: b"PK the pack", "empty.pdf": b""}
    register = tmp_path / "register.md"
    register.write_text("", encoding="utf-8")
    bot = Bot(api, OWNER, [register])

    def run(*updates: dict[str, Any]) -> list[str]:
        before = len(api.sent)
        api.rounds = [list(updates)]
        bot.step()
        return api.texts[before:]

    return run


# --- the listed test ----------------------------------------------------------------------------
def test_intake_passes_files_and_the_reference_to_the_manual_intake(
    send: Send, monkeypatch: pytest.MonkeyPatch
) -> None:
    given: list[Intake] = []

    def take_in(intake: Intake, store: ObjectStore) -> IntakeResult:
        given.append(intake)
        return IntakeResult(7, len(given) == 1, 1, 0)

    monkeypatch.setattr(module, "take_in", take_in)
    answers = send(said(f"/intake {REF} id:41495"), gave(NOTICE), gave(PACK))
    assert [(i.tender_ref, i.egp_tender_id, i.supplied_by) for i in given] == [
        (REF, "41495", "OWNER")
    ] * 2
    assert [(f.name, f.data) for i in given for f in i.files] == [
        (NOTICE, b"%PDF notice"),
        (PACK, b"PK the pack"),
    ]
    assert "tender 7" in answers[1]


def test_the_files_become_a_tender_added_by_hand(send: Send) -> None:
    send(said(f"/intake {REF}"), gave(NOTICE), gave(PACK), gave(PACK))
    [tender] = Tender.objects.all()
    assert tender.tender_ref == REF
    assert tender.is_software is True
    assert Document.objects.filter(tender=tender).count() == 2
    mark = manual_mark(tender.pk)
    assert mark is not None
    assert mark.supplied_by == ("OWNER",)


def test_several_files_sent_together_with_one_caption(send: Send) -> None:
    """Telegram gives an album as one message per file; only the first has the caption."""
    send(gave(NOTICE, f"/intake {REF}"), gave(PACK))
    assert Document.objects.filter(tender__tender_ref=REF).count() == 2


def test_a_file_without_a_reference_is_not_taken(send: Send) -> None:
    [answer] = send(gave(NOTICE))
    assert "/intake" in answer
    assert not TenderSource.objects.exists()
    [usage] = send(said("/intake"))
    assert "/intake <reference>" in usage


def test_the_reference_is_forgotten_after_done_and_after_a_while(
    send: Send, monkeypatch: pytest.MonkeyPatch
) -> None:
    send(said(f"/intake {REF}"), said("/intake done"), gave(NOTICE))
    assert not Document.objects.exists()
    monkeypatch.setattr(module, "KEPT", timedelta(0))
    send(said(f"/intake {REF}"), gave(NOTICE))
    assert not Document.objects.exists()


def test_what_the_intake_refuses_is_said(send: Send) -> None:
    answers = send(said(f"/intake {REF}"), gave("empty.pdf"))
    assert "empty" in answers[1]
    answers = send(said(f"/intake {REF}"), gave(PACK, size=21 * 1024 * 1024))
    assert "20 MB" in answers[1]
    assert not Document.objects.exists()


def test_a_photo_must_be_sent_as_a_file(send: Send) -> None:
    update = said("")
    update["message"] |= {"photo": [{"file_id": "x"}]}
    [answer] = send(update)
    assert "as a file" in answer


def test_a_storage_failure_is_said_and_stores_nothing(
    send: Send, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken() -> ObjectStore:
        raise StorageError("no bucket")

    monkeypatch.setattr(module, "object_store_from_settings", broken)
    answers = send(said(f"/intake {REF}"), gave(NOTICE))
    assert "storage" in answers[1]
    assert not Document.objects.exists()


def test_a_strangers_file_is_ignored(send: Send) -> None:
    send(said(f"/intake {REF}"))
    assert send(gave(NOTICE, f"/intake {REF}", STRANGER)) == []
    assert not Document.objects.exists()
