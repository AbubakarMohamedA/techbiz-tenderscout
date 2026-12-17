"""Both channels switched on with made-up receivers, and a clock the test sets. Nothing leaves the
machine."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from typing import Any

import pytest

from tenderscout.monitoring import checks
from tests.board.conftest import Clock, api, both_on, clock
from tests.board.nights import at
from tests.monitoring.nights import MORNING
from tests.notify.conftest import mail_on
from tests.packs.conftest import notice_html
from tests.scheduling.conftest import redis_client

__all__ = ["api", "both_on", "clock", "mail_on", "notice_html", "redis_client"]

type Llm = Callable[..., None]


@pytest.fixture
def morning(clock: Clock, monkeypatch: pytest.MonkeyPatch) -> Clock:
    """Thursday 08:00; the bot was installed on the first of the month."""
    clock(MORNING)
    monkeypatch.setattr(checks, "installed_at", lambda: at("2026-12-01 00:00"))
    return clock


@pytest.fixture
def llm(settings: Any) -> Llm:
    """Changes the Claude settings: `llm(auth_mode="api_key")`."""

    def change(**values: Any) -> None:
        env = settings.TENDERSCOUT_ENV
        settings.TENDERSCOUT_ENV = dataclasses.replace(
            env, llm=dataclasses.replace(env.llm, **values)
        )

    return change
