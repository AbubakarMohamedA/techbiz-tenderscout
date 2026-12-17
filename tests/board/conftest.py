"""Both channels switched on with made-up receivers, and a clock the test sets. Nothing leaves the
machine: Django keeps the e-mails in `mail.outbox`, and `FakeApi` stands in for Telegram."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from datetime import datetime
from typing import Any

import pytest
from django.utils import timezone

from tests.board.nights import TONIGHT, at
from tests.notify.conftest import Configure, mail_on
from tests.packs.conftest import notice_html, store
from tests.storage.conftest import s3
from tests.telegram.fake_api import OWNER, FakeApi

__all__ = ["mail_on", "notice_html", "s3", "store"]

type Clock = Callable[[str], datetime]


@pytest.fixture
def api() -> FakeApi:
    return FakeApi()


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    """Sets the time in Nairobi: `clock("2026-12-17 02:00")`. It starts in the night."""

    def set_to(text: str) -> datetime:
        moment = at(text)
        monkeypatch.setattr(timezone, "now", lambda: moment)
        return moment

    set_to(TONIGHT)
    return set_to


@pytest.fixture
def both_on(settings: Any, mail_on: Configure) -> None:
    mail_on(channels=("email", "telegram"))
    env = settings.TENDERSCOUT_ENV
    telegram = dataclasses.replace(
        env.notify.telegram, bot_token="1:fake", owner_user_id=OWNER
    )
    notify = dataclasses.replace(env.notify, telegram=telegram)
    crawl = dataclasses.replace(env.crawl, egp_enabled=True)
    settings.TENDERSCOUT_ENV = dataclasses.replace(env, notify=notify, crawl=crawl)
