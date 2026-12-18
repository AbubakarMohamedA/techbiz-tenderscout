"""Settings of the safety controls, and stored files, for these tests."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Iterator
from typing import Any

import pytest

from tenderscout.documents import pack_rows, process
from tests.documents.store import MemoryStore
from tests.security.clamd import FakeClamd, running


@pytest.fixture
def safety(settings: Any) -> Callable[..., None]:
    """Change the safety settings, or `app_env`, for this test."""

    def change(app_env: str = "dev", **values: str) -> None:
        env = settings.TENDERSCOUT_ENV
        settings.TENDERSCOUT_ENV = dataclasses.replace(
            env, app_env=app_env, safety=dataclasses.replace(env.safety, **values)
        )

    return change


@pytest.fixture
def clamd(safety: Callable[..., None]) -> Iterator[FakeClamd]:
    with running() as server:
        safety(clamd_address=server.address)
        yield server


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> MemoryStore:
    fake = MemoryStore()
    for module in (process, pack_rows):
        monkeypatch.setattr(module, "object_store_from_settings", lambda: fake)
    return fake
