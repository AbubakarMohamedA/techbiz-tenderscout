"""What the bot does when Telegram or the database fails, and with very long or odd texts."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from django.db import OperationalError
from django.utils import timezone

from tenderscout.db.models import Document, TenderDecision
from tenderscout.telegram.api import MAX_TEXT, TelegramError
from tenderscout.telegram.bot import Bot
from tenderscout.telegram.card import time_left
from tenderscout.telegram.messages import cut, pages
from tests.telegram.fake_api import OWNER, Ask, FakeApi, gave, software

pytestmark = [
    pytest.mark.fr("FR-043"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("telegram_on", "redis_client"),
]


def units(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def test_the_loop_survives_a_database_that_is_away(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    waits: list[float] = []
    monkeypatch.setattr("time.sleep", waits.append)
    monkeypatch.setattr("tenderscout.telegram.bot.close_old_connections", lambda: None)
    failures: list[Exception] = [OperationalError("away"), TelegramError(401)]

    def deliver(api: Any, owner: int) -> None:
        raise failures.pop(0)

    monkeypatch.setattr("tenderscout.telegram.bot.deliver_waiting", deliver)
    register = tmp_path / "register.md"
    register.write_text("", encoding="utf-8")
    with pytest.raises(TelegramError):
        Bot(FakeApi(), OWNER, [register]).run()
    assert waits == [30]


def test_a_file_that_telegram_does_not_give_is_said(
    tmp_path: Path, api: FakeApi
) -> None:
    api.refuse = lambda method, what: (
        TelegramError(400) if method == "download" else None
    )
    api.rounds = [[gave("a.pdf", "/intake A/1")]]
    register = tmp_path / "register.md"
    register.write_text("", encoding="utf-8")
    Bot(api, OWNER, [register]).step()
    assert "Send it again" in api.texts[0]
    assert not Document.objects.exists()


def test_words_that_are_no_command_change_nothing(ask: Ask) -> None:
    tender = software()
    assert "I do not know" in ask(f"pursue {tender.pk}")[0]
    assert not TenderDecision.objects.exists()


def test_long_texts_fit_in_messages() -> None:
    long_line = "🙂" * MAX_TEXT
    found = pages(f"first\n{long_line}\nlast")
    assert all(units(page) <= MAX_TEXT for page in found)
    assert "".join(found).replace("\n", "") == f"first{long_line}last"
    short = cut("word " * MAX_TEXT)
    assert units(short) <= MAX_TEXT
    assert short.endswith("…")
    assert cut("one") == "one"


@pytest.mark.parametrize(
    ("left", "text"),
    [
        (timedelta(days=8, hours=23, seconds=30), "8 d 23 h left"),
        (timedelta(hours=3, minutes=5, seconds=30), "3 h 5 min left"),
        (timedelta(minutes=-1), "closed"),
    ],
)
def test_time_left(left: timedelta, text: str) -> None:
    assert time_left(timezone.now() + left) == text
