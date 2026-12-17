"""The Telegram channel switched on with a made-up token. No test reaches Telegram: every one uses
`FakeApi` or a stand-in for the network."""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any

import pytest

from common.storage import ObjectStore
from tenderscout.telegram import files as files_module
from tenderscout.telegram.bot import Bot
from tests.packs.conftest import notice_html, store
from tests.scheduling.conftest import redis_client
from tests.storage.conftest import s3
from tests.telegram.fake_api import OWNER, Ask, FakeApi, pressed, said

__all__ = ["notice_html", "redis_client", "s3", "store"]


@pytest.fixture
def api() -> FakeApi:
    return FakeApi()


@pytest.fixture
def telegram_on(settings: Any, notice_html: list[str]) -> None:
    env = settings.TENDERSCOUT_ENV
    telegram = dataclasses.replace(
        env.notify.telegram, bot_token="1:fake", owner_user_id=OWNER
    )
    notify = dataclasses.replace(env.notify, channels=("telegram",), telegram=telegram)
    settings.TENDERSCOUT_ENV = dataclasses.replace(env, notify=notify)


@pytest.fixture
def ask(
    api: FakeApi, store: ObjectStore, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Ask:
    """Types these messages in the main chat and returns the answers. A `press:` is a button."""
    monkeypatch.setattr(files_module, "object_store_from_settings", lambda: store)
    register = tmp_path / "register.md"
    register.write_text("", encoding="utf-8")
    bot = Bot(api, OWNER, [register])

    def run(*messages: str) -> list[str]:
        before = len(api.sent)
        api.rounds = [
            [
                pressed(text.removeprefix("press:"))
                if text.startswith("press:")
                else said(text)
                for text in messages
            ]
        ]
        bot.step()
        return api.texts[before:]

    return run
