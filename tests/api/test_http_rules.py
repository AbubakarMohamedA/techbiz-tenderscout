"""
Module name   : tests.api.test_http_rules
Purpose       : HTTP rules and logging over the real stack (IT-060..IT-071, IT-127, IT-128).
Description   : JSON whatever the Accept header; security headers on every response
                (nosniff, no-store, CSP, frame denial, no Server banner from Django); request
                ID taken only when it is a UUID (any other value ignored, never rejected); 405 with
                Allow for a method a path does not define; the pre-authentication address limit; the
                access log is JSON with the request ID and never the token, query string or a
                personal value; a refused token writes a security event (3D §4.5, §4.11
                "Logging", §4.12 B-8; S3-OPS-02..S3-OPS-05, S3-API-17, S3-SEC-16).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 API-01, LOG-01   Requirements : REQ-TBD
Unit tests    : (this file)
Hard-coding approval : none
Sample execute: .venv/bin/pytest tests/api/test_http_rules.py

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
2026-12-13 | R25    | CR-0001   | CI run   | IT-127, IT-128 (Schemathesis ST201, ST204)
"""

from __future__ import annotations

import json
import logging
import uuid
from collections.abc import Callable, Iterator

import pytest
from rest_framework.test import APIClient

from common.logging import JsonFormatter
from tests.support.tokens import bearer, forged, token

URL = "/api/v1/applications"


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
    targets = [logging.getLogger("citizen_api")]
    for logger in targets:
        logger.addHandler(handler)
    yield handler.lines
    for logger in targets:
        logger.removeHandler(handler)


def test_it060_json_whatever_the_accept_header(api: APIClient) -> None:
    response = api.get(URL, HTTP_ACCEPT="text/html", **bearer(token()))
    assert response.status_code == 200
    assert response["Content-Type"] == "application/json"


def test_it061_security_headers_on_every_response(api: APIClient) -> None:
    for response in (api.get("/health/live"), api.get(URL), api.get("/nope")):
        assert response["X-Content-Type-Options"] == "nosniff"
        assert response["Cache-Control"] == "no-store"
        assert "default-src 'none'" in response["Content-Security-Policy"]
        assert response["X-Frame-Options"] == "DENY"
        assert response["Referrer-Policy"] == "no-referrer"
        assert "X-Powered-By" not in response


def test_it062_only_uuid_request_ids_are_echoed(api: APIClient) -> None:
    response = api.get("/health/live", HTTP_X_REQUEST_ID="evil\r\nSet-Cookie: x")
    assert response["X-Request-ID"] != "evil\r\nSet-Cookie: x"
    assert len(response["X-Request-ID"]) == 36


def test_it127_malformed_request_id_is_ignored_not_rejected(api: APIClient) -> None:
    for value in ("=", "0`%$?S`", "not-a-uuid"):
        response = api.get(URL, HTTP_X_REQUEST_ID=value, **bearer(token()))
        assert response.status_code == 200
        request_id = response["X-Request-ID"]
        assert str(uuid.UUID(request_id)) == request_id
        assert response.json()["metadata"]["requestId"] == request_id


def test_it128_undeclared_methods_are_405_with_allow(api: APIClient) -> None:
    for path in (URL, "/health/live", "/health/ready"):
        for method in ("TRACE", "QUERY", "PUT", "DELETE"):
            response = api.generic(method, path, **bearer(token()))
            assert response.status_code == 405, (method, path)
            assert response["Content-Type"].startswith("application/problem+json")
            assert response.json()["code"] == "METHOD_NOT_ALLOWED"
            assert "GET" in [m.strip() for m in response["Allow"].split(",")]


def test_it063_pre_auth_address_limit(
    api: APIClient, with_limits: Callable[..., None]
) -> None:
    with_limits(ip_per_min=2)
    assert api.get(URL).status_code == 401
    assert api.get(URL).status_code == 401
    response = api.get(URL)
    assert response.status_code == 429
    assert response["Retry-After"]
    assert api.get("/health/live").status_code == 200  # probes are not limited


def test_it070_access_log_is_json_without_token_or_query(
    api: APIClient, log_lines: list[str]
) -> None:
    secret_token = token()
    rid = "11111111-2222-4333-8444-555555555555"
    api.get(f"{URL}?limit=2", HTTP_X_REQUEST_ID=rid, **bearer(secret_token))
    records = [json.loads(line) for line in log_lines]
    access = [r for r in records if r["event"] == "http.request"]
    assert access
    line = access[-1]
    assert line["requestId"] == rid
    assert line["endpoint"] == "/api/<str:version>/applications"
    assert line["status"] == 200
    assert line["userId"] == "citizen-demo-001"
    assert line["clientAddress"] == "127.0.0.0"
    joined = "\n".join(log_lines)
    assert secret_token.split(".")[2] not in joined
    assert "limit=2" not in joined


def test_it071_refused_token_writes_a_security_event(
    api: APIClient, log_lines: list[str]
) -> None:
    api.get(URL, **bearer(forged()))
    events = [json.loads(line) for line in log_lines]
    failures = [e for e in events if e["event"] == "security.authentication_failed"]
    assert failures
    assert failures[0]["code"] == "AUTH_REQUIRED"
    assert failures[0]["reason"] == "InvalidSignatureError"
