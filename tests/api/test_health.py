"""
Module name   : tests.api.test_health
Purpose       : Health probes (IT-001..IT-004).
Description   : /health/live and /health/ready answer without a token and carry the ICTA
                metadata; ready is 503 "fail" when the database cannot be reached, with no
                detail in the body (S3-API-18; 3D §4.12 B-10).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 OPS-01      Requirements : REQ-TBD
Unit tests    : (this file)
Hard-coding approval : none
Sample execute: .venv/bin/pytest tests/api/test_health.py

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

import pytest
from rest_framework.test import APIClient

from applications.repositories import InMemoryApplicationRepository
from common.errors import DatabaseUnavailable


def test_it001_live_is_200_without_a_token(api: APIClient) -> None:
    response = api.get("/health/live")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "pass"
    assert body["metadata"]["requestId"] == response["X-Request-ID"]


def test_it002_ready_is_200_with_the_memory_driver(api: APIClient) -> None:
    response = api.get("/health/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "pass"


def test_it003_ready_is_503_when_the_database_is_down(
    api: APIClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def down(self: object) -> bool:
        raise DatabaseUnavailable(None)

    monkeypatch.setattr(InMemoryApplicationRepository, "ping", down)
    response = api.get("/health/ready")
    assert response.status_code == 503
    assert set(response.json()) == {"status", "metadata"}
    assert response.json()["status"] == "fail"


def test_it004_probes_are_not_rate_limited_or_authenticated(api: APIClient) -> None:
    response = api.get("/health/live", HTTP_AUTHORIZATION="Bearer not.a.token")
    assert response.status_code == 200
    assert "X-RateLimit-Limit" not in response
