from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from redis import Redis

from tenderscout.llm import runner
from tests.llm.conftest import LlmEnv
from tests.scheduling.conftest import redis_client

__all__ = ["redis_client"]


@pytest.fixture
def claude_on(settings: Any, redis_client: Redis) -> LlmEnv:
    """The queue runs, with the fake client of every test (conftest.fake_llm)."""
    change = LlmEnv(settings)
    change(production_mode="full", min_seconds_between_tasks=0)
    return change


@pytest.fixture
def ask_claude(claude_on: LlmEnv) -> Callable[[], int]:
    """Run the waiting Claude tasks, as the LLM worker does."""
    return runner.drain
