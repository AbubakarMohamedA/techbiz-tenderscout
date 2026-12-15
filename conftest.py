"""Repository-wide pytest setup: the FR marker and `--fr` option (README §3.2), the quality
and live markers, and a clean rate-limit cache for every test."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from django.core.cache import cache


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--fr",
        action="store",
        default=None,
        help="run only tests for this FR, e.g. FR-020",
    )


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers", "fr(id): functional requirement this test belongs to"
    )
    config.addinivalue_line("markers", "quality: AI quality test on the evaluation set")
    config.addinivalue_line(
        "markers", "live: calls real external services; never run in CI"
    )


def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    fr = config.getoption("--fr")
    if not fr:
        return
    keep = [
        i
        for i in items
        if any(m.args and m.args[0] == fr for m in i.iter_markers("fr"))
    ]
    config.hook.pytest_deselected(items=[i for i in items if i not in keep])
    items[:] = keep


@pytest.fixture(autouse=True)
def _clean_cache() -> Iterator[None]:
    cache.clear()
    yield
    cache.clear()
