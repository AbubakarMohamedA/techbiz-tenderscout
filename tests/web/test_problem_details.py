"""Every error outside the admin pages is RFC 9457 Problem Details with no internals (kept
from the kit): unknown route, wrong method, bad Host header, unexpected exception."""

from __future__ import annotations

from typing import Any

import pytest
from django.test import Client

from health import views

pytestmark = [pytest.mark.fr("FR-001"), pytest.mark.django_db]

PROBLEM_KEYS = {"type", "title", "status", "code", "requestId", "timestamp"}
LEAKS = ("Traceback", "RuntimeError", "psycopg", "SELECT", "django", 'File "')


def _assert_problem(response: Any, status: int, code: str) -> dict[str, Any]:
    assert response.status_code == status
    assert response["Content-Type"].startswith("application/problem+json")
    body: dict[str, Any] = response.json()
    assert PROBLEM_KEYS <= set(body)
    assert body["code"] == code
    assert body["requestId"] == response["X-Request-ID"]
    assert body["type"] == f"/problems/{code.lower().replace('_', '-')}"
    text = response.content.decode()
    assert not any(leak in text for leak in LEAKS)
    return body


def test_unknown_route_is_404(client: Client) -> None:
    _assert_problem(client.get("/nothing-here"), 404, "RESOURCE_NOT_FOUND")
    _assert_problem(client.get("/"), 404, "RESOURCE_NOT_FOUND")


def test_wrong_method_is_405(client: Client) -> None:
    _assert_problem(client.post("/health/live", {}), 405, "METHOD_NOT_ALLOWED")


def test_bad_host_header_is_400(client: Client) -> None:
    response = client.get("/health/live", HTTP_HOST="evil.example.com")
    _assert_problem(response, 400, "MALFORMED_REQUEST")


def test_unexpected_error_is_500_without_internals(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def boom() -> bool:
        raise RuntimeError("SELECT secret FROM tender -- psycopg detail")

    monkeypatch.setattr(views, "database_reachable", boom)
    client = Client(raise_request_exception=False)
    body = _assert_problem(client.get("/health/ready"), 500, "SERVER_ERROR")
    assert "details" not in body
