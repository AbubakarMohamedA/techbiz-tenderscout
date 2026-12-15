"""
Module name   : conftest
Purpose       : Shared pytest fixtures: clean caches per test, an API client and tokens.
Description   : Every test starts with empty rate-limit counters, a fresh key source and
                repository choice, and the throwaway IdP key pair of config.settings.test
                (3D §5.3.6). with_limits() swaps the configured limits for one test.
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 TST-01      Requirements : REQ-TBD
Unit tests    : (fixtures)
Hard-coding approval : none
Sample execute: def test_x(api): api.get("/health/live")

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

import dataclasses
import shutil
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from django.conf import settings
from django.core.cache import cache
from rest_framework.test import APIClient

from applications.repositories import get_repository
from common.auth import key_source


@pytest.fixture(autouse=True, scope="session")
def _throwaway_keys() -> Iterator[None]:
    """The test IdP key pair lives outside the repository and is removed afterwards."""
    yield
    shutil.rmtree(settings.TEST_KEYS_DIR, ignore_errors=True)


@pytest.fixture(autouse=True)
def _clean_state() -> Iterator[None]:
    cache.clear()
    key_source.cache_clear()
    get_repository.cache_clear()
    yield
    cache.clear()
    key_source.cache_clear()
    get_repository.cache_clear()


@pytest.fixture
def api() -> APIClient:
    return APIClient()


@pytest.fixture
def with_limits(monkeypatch: pytest.MonkeyPatch) -> Callable[..., None]:
    def apply(**changes: Any) -> None:
        config = settings.SERVICE_CONFIG
        limits = dataclasses.replace(config.limits, **changes)
        monkeypatch.setattr(
            settings, "SERVICE_CONFIG", dataclasses.replace(config, limits=limits)
        )

    return apply
