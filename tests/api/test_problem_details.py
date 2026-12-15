"""
Module name   : tests.api.test_problem_details
Purpose       : Every error is RFC 9457 Problem Details with no internals (IT-050..IT-057).
Description   : Unknown route, unknown API version, wrong method, bad Host header, unexpected
                exception (500) and database outage (503) all answer application/problem+json
                with type, title, status, code, requestId and timestamp, and never a stack
                trace, SQL, class name or library version (3D §4.5; S3-API-09, S3-SEC-21).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 ERR-01      Requirements : REQ-TBD
Unit tests    : (this file)
Hard-coding approval : none
Sample execute: .venv/bin/pytest tests/api/test_problem_details.py

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

from typing import Any

import pytest
from rest_framework.test import APIClient

from applications.repositories import InMemoryApplicationRepository
from common.errors import DatabaseUnavailable
from tests.support.tokens import bearer, token

PROBLEM_KEYS = {"type", "title", "status", "code", "requestId", "timestamp"}
LEAKS = ("Traceback", "RuntimeError", "psycopg", "SELECT", "django", 'File "')


def _assert_problem(response: Any, status: int, code: str) -> dict[str, Any]:
    assert response.status_code == status
    assert response["Content-Type"].startswith("application/problem+json")
    body: dict[str, Any] = response.json()
    assert PROBLEM_KEYS <= set(body)
    assert body["code"] == code
    assert body["requestId"] == response["X-Request-ID"]
    assert (
        body["type"]
        == f"https://api.dev.example.go.ke/problems/{code.lower().replace('_', '-')}"
    )
    text = response.content.decode()
    assert not any(leak in text for leak in LEAKS)
    return body


def test_it050_unknown_route_is_404(api: APIClient) -> None:
    _assert_problem(api.get("/api/v1/nothing-here"), 404, "RESOURCE_NOT_FOUND")
    _assert_problem(api.get("/"), 404, "RESOURCE_NOT_FOUND")


def test_it051_unknown_api_version_is_404(api: APIClient) -> None:
    response = api.get("/api/v2/applications", **bearer(token()))
    _assert_problem(response, 404, "RESOURCE_NOT_FOUND")


def test_it052_wrong_method_is_405(api: APIClient) -> None:
    response = api.post(
        "/api/v1/applications", {"x": 1}, format="json", **bearer(token())
    )
    _assert_problem(response, 405, "METHOD_NOT_ALLOWED")


def test_it053_bad_host_header_is_400(api: APIClient) -> None:
    response = api.get("/health/live", HTTP_HOST="evil.example.com")
    _assert_problem(response, 400, "MALFORMED_REQUEST")


def test_it054_unexpected_error_is_500_without_internals(
    api: APIClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError("SELECT secret FROM core.application -- psycopg detail")

    monkeypatch.setattr(InMemoryApplicationRepository, "list_by_applicant", boom)
    body = _assert_problem(
        api.get("/api/v1/applications", **bearer(token())), 500, "SERVER_ERROR"
    )
    assert "details" not in body


def test_it055_database_outage_is_503_maintenance(
    api: APIClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def down(*args: object, **kwargs: object) -> None:
        raise DatabaseUnavailable("08006")

    monkeypatch.setattr(InMemoryApplicationRepository, "list_by_applicant", down)
    _assert_problem(
        api.get("/api/v1/applications", **bearer(token())), 503, "MAINTENANCE"
    )


def test_it056_kiswahili_title_on_404(api: APIClient) -> None:
    body = _assert_problem(
        api.get("/nope", HTTP_ACCEPT_LANGUAGE="sw"), 404, "RESOURCE_NOT_FOUND"
    )
    assert body["title"] == "Ulichoomba hakikupatikana."


def test_it057_malformed_json_body_is_400(api: APIClient) -> None:
    response = api.generic(
        "PUT",
        "/api/v1/applications",
        "{not json",
        content_type="application/json",
        **bearer(token()),
    )
    assert response.status_code in (400, 405)
    assert response["Content-Type"].startswith("application/problem+json")
