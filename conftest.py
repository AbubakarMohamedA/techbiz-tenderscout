"""Repository-wide pytest setup: the FR marker and `--fr` option (README §3.2), the quality
and live markers, a fake Claude and a clean rate-limit cache for every test, and a clear stop
when the test database (PostgreSQL, tools/dev-db.sh) does not answer: database tests are never
skipped."""

from __future__ import annotations

import socket
from collections.abc import Iterator
from typing import Any

import pytest
from django.core.cache import cache

START_COMMAND = "tools/dev-db.sh start"


def database_unreachable_message(db: dict[str, Any]) -> str | None:
    """None when the database server accepts connections, else what to do about it."""
    host, port = str(db.get("HOST") or "127.0.0.1"), int(db.get("PORT") or 5432)
    try:
        with socket.create_connection((host, port), timeout=3):
            return None
    except OSError as error:
        return (
            f"PostgreSQL does not answer on {host}:{port} ({error.strerror or error}). "
            f"Start it with: {START_COMMAND}  (make check starts it for you)"
        )


@pytest.fixture(scope="session")
def django_db_modify_db_settings(django_db_modify_db_settings: None) -> None:
    from django.conf import settings

    message = database_unreachable_message(settings.DATABASES["default"])
    if message:
        pytest.exit(message, returncode=1)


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
def fake_llm(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Every Claude client the bot makes is this fake one (README §4.4): script its replies.
    Only tests marked `live` get the real ones."""
    from tenderscout.llm import factory
    from tests.llm.fake_client import FakeClaude

    claude = FakeClaude()
    if request.node.get_closest_marker("live") is None:
        monkeypatch.setattr(factory, "make_client", claude.client)
    return claude


@pytest.fixture(autouse=True)
def fake_embedder(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> Any:
    """The embedding model the bot uses is this small deterministic fake (FR-006): no network,
    no model download, no torch. Only tests marked `live` get the real model."""
    from django.conf import settings

    from tenderscout.embeddings import model
    from tests.embeddings.fake_embedder import FakeEmbedder

    fake = FakeEmbedder(dim=settings.TENDERSCOUT_ENV.embeddings.dim)
    if request.node.get_closest_marker("live") is None:
        monkeypatch.setattr(model, "make_embedder", lambda: fake)
    return fake


@pytest.fixture(autouse=True)
def _clean_cache() -> Iterator[None]:
    cache.clear()
    yield
    cache.clear()
