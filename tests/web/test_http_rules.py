"""HTTP rules and logging over the real stack (kept from the kit): security headers on every
response, request IDs only from UUIDs, 405 with Allow, the pre-authentication address limit on
the admin, and a JSON access log that never holds a password, cookie or query string."""

from __future__ import annotations

import dataclasses
import json
import logging
import uuid
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from django.conf import settings
from django.test import Client

from common.logging import JsonFormatter

pytestmark = [pytest.mark.fr("FR-001"), pytest.mark.django_db]

LOGIN = "/admin/login/"


class _Capture(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.setFormatter(JsonFormatter())
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(self.format(record))


@pytest.fixture
def log_lines() -> Iterator[list[str]]:
    handler = _Capture()
    logger = logging.getLogger("tenderscout")
    logger.addHandler(handler)
    yield handler.lines
    logger.removeHandler(handler)


@pytest.fixture
def with_limits(monkeypatch: pytest.MonkeyPatch) -> Callable[..., None]:
    def apply(**changes: Any) -> None:
        env = settings.TENDERSCOUT_ENV
        web = dataclasses.replace(env.web, **changes)
        monkeypatch.setattr(
            settings, "TENDERSCOUT_ENV", dataclasses.replace(env, web=web)
        )

    return apply


def test_security_headers_on_every_response(client: Client) -> None:
    for response in (client.get("/health/live"), client.get(LOGIN), client.get("/no")):
        assert response["X-Content-Type-Options"] == "nosniff"
        assert response["Cache-Control"] == "no-store"
        assert "frame-ancestors 'none'" in response["Content-Security-Policy"]
        assert response["X-Frame-Options"] == "DENY"
        assert response["Cross-Origin-Opener-Policy"] == "same-origin"
        assert "X-Powered-By" not in response


def test_only_uuid_request_ids_are_echoed(client: Client) -> None:
    response = client.get("/health/live", HTTP_X_REQUEST_ID="evil\r\nSet-Cookie: x")
    assert len(response["X-Request-ID"]) == 36
    rid = "6f1c9a52-3b0e-4b8e-9a63-2d1f0c7e4b11"
    assert client.get("/health/live", HTTP_X_REQUEST_ID=rid)["X-Request-ID"] == rid
    other = client.get("/health/live", HTTP_X_REQUEST_ID="not-a-uuid")["X-Request-ID"]
    assert str(uuid.UUID(other)) == other


def test_undeclared_methods_are_405_with_allow(client: Client) -> None:
    for path in ("/health/live", "/health/ready"):
        for method in ("TRACE", "PUT", "DELETE"):
            response = client.generic(method, path)
            assert response.status_code == 405, (method, path)
            assert response["Content-Type"].startswith("application/problem+json")
            assert response.json()["code"] == "METHOD_NOT_ALLOWED"
            assert "GET" in [m.strip() for m in response["Allow"].split(",")]


def test_pre_auth_address_limit_guards_the_admin(
    client: Client, with_limits: Callable[..., None]
) -> None:
    with_limits(ip_per_min=2)
    assert client.get(LOGIN).status_code == 200
    assert client.get(LOGIN).status_code == 200
    response = client.get(LOGIN)
    assert response.status_code == 429
    assert response["Retry-After"]
    assert response.json()["code"] == "RATE_LIMITED"
    assert client.get("/health/live").status_code == 200  # probes are not limited


def test_access_log_is_json_without_secrets_or_query(
    client: Client, log_lines: list[str]
) -> None:
    rid = "11111111-2222-4333-8444-555555555555"
    client.post(
        f"{LOGIN}?next=/admin/&token=query-secret",
        {"username": "nobody", "password": "posted-password-value"},
        HTTP_X_REQUEST_ID=rid,
    )
    records = [json.loads(line) for line in log_lines]
    access = [r for r in records if r["event"] == "http.request"]
    assert access
    line = access[-1]
    assert line["requestId"] == rid
    assert line["endpoint"] == "/admin/login/"
    assert line["method"] == "POST"
    assert line["clientAddress"] == "127.0.0.0"
    joined = "\n".join(log_lines)
    assert "posted-password-value" not in joined
    assert "query-secret" not in joined


def test_access_log_names_the_signed_in_user_by_id_only(
    client: Client, log_lines: list[str], django_user_model: Any
) -> None:
    user = django_user_model.objects.create_user(
        username="ops.person", password="a-long-test-password-9x!", is_staff=True
    )
    client.force_login(user)
    client.get("/admin/")
    line = [json.loads(x) for x in log_lines if '"http.request"' in x][-1]
    assert line["userId"] == str(user.pk)
    assert "ops.person" not in "\n".join(log_lines)
