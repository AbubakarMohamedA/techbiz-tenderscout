"""Shared pieces of the Claude tests: settings, a clock that can be moved, and two task kinds."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone
from pydantic import BaseModel, ConfigDict
from redis import Redis

from tenderscout.db.models import LlmTask, Notification
from tenderscout.llm import kinds
from tests.scheduling.conftest import redis_client

__all__ = ["redis_client"]

EAT = ZoneInfo("Africa/Nairobi")
NIGHT = datetime(2027, 1, 4, 2, 14, tzinfo=EAT)  # a Monday, 02:14


class Title(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str


class Clock:
    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def move(self, **delta: float) -> None:
        self.now += timedelta(**delta)


class LlmEnv:
    """Changes the Claude settings for one test: `llm_env(auth_mode="api_key")`."""

    def __init__(self, django_settings: Any) -> None:
        self._settings = django_settings

    def __call__(self, **values: Any) -> None:
        env = self._settings.TENDERSCOUT_ENV
        self._settings.TENDERSCOUT_ENV = replace(env, llm=replace(env.llm, **values))


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    moving = Clock(NIGHT)
    monkeypatch.setattr(timezone, "now", moving)
    return moving


@pytest.fixture
def llm_env(settings: Any) -> LlmEnv:
    change = LlmEnv(settings)
    change(production_mode="full", oauth_token="fake-oauth", api_key="fake-key")
    return change


type Chunks = dict[int, kinds.Chunk]


@pytest.fixture
def queue(
    llm_env: LlmEnv, clock: Clock, redis_client: Redis, monkeypatch: pytest.MonkeyPatch
) -> Chunks:
    """A working queue with a JSON kind (EXTRACT) and a text kind (DRAFT). Returns the chunks
    by id: add to it."""
    chunks: Chunks = {}

    def load(ids: Iterable[int]) -> Chunks:
        return {i: chunks[i] for i in ids if i in chunks}

    monkeypatch.setattr(kinds, "KINDS", {})
    for name, schema in (("EXTRACT", Title), ("DRAFT", None)):
        kinds.register(
            kinds.TaskKind(
                name=name,
                model="extract",
                system=f"You do {name}.",
                instruction=lambda params: f"Question {params.get('n', '')}",
                schema=schema,
                load=load,
            )
        )
    return chunks


def statuses() -> list[str | None]:
    return list(LlmTask.objects.order_by("id").values_list("status", flat=True))


def alerts() -> list[str]:
    """The messages waiting for the owner, oldest first."""
    rows = Notification.objects.filter(template__startswith="llm_").order_by("id")
    # The System Admin gets a copy of each by e-mail (FR-047).
    return [str(row.payload["text"]) for row in rows.filter(channel="telegram")]
