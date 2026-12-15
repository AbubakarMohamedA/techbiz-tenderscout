"""Health probes (kept from the kit): /health/live and /health/ready answer without a login;
ready is 503 "fail" when the database cannot be reached, with no detail in the body."""

from __future__ import annotations

import pytest
from django.db import OperationalError
from django.test import Client

from health import views

pytestmark = [pytest.mark.fr("FR-001"), pytest.mark.django_db]


def test_live_is_200_without_a_login(client: Client) -> None:
    response = client.get("/health/live")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "pass"
    assert body["metadata"]["requestId"] == response["X-Request-ID"]
    assert body["metadata"]["sourceSystem"] == "tenderscout"


def test_ready_is_200_when_the_database_answers(client: Client) -> None:
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "pass"


def test_ready_is_503_when_the_database_is_down(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    def down() -> None:
        raise OperationalError("could not connect to server: secret detail")

    monkeypatch.setattr(views, "database_reachable", lambda: down())
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert set(response.json()) == {"status", "metadata"}
    assert response.json()["status"] == "fail"
    assert b"secret detail" not in response.content


def test_probes_are_not_rate_limited(client: Client) -> None:
    response = client.get("/health/live")
    assert response.status_code == 200
    assert "X-RateLimit-Limit" not in response
