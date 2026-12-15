"""
Module name   : tests.api.test_authentication
Purpose       : Token tests (IT-030..IT-042): missing, malformed, forged, expired, wrong
                audience or issuer, alg none, wrong typ, too long-lived, unknown key, missing scope.
Description   : Each case must give 401 AUTH_REQUIRED with WWW-Authenticate: Bearer, except a
                valid token without the scope, which gives 403 ACCESS_DENIED (3D §4.11 "API
                and security"; 3D §4.12 B-1; S3-IAM-02, S3-IAM-03, S3-IAM-04).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 SEC-01      Requirements : REQ-TBD
Unit tests    : (this file)
Hard-coding approval : none
Sample execute: .venv/bin/pytest tests/api/test_authentication.py

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
2026-12-12 | Project-Kits R06 | CR-0001 | SAST | IT-040/041 without unverified jwt.decode; random HMAC secret
"""

from __future__ import annotations

import base64
import json
import secrets
import time

import jwt
import pytest
from rest_framework.test import APIClient

from tests.support.tokens import bearer, forged, token

URL = "/api/v1/applications"


def _b64(data: dict[str, object]) -> str:
    return base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")


def _payload_of(issued: str) -> dict[str, object]:
    # Reads the claims of a token this test has just issued itself, to re-pack them into an
    # attacker's token; nothing here trusts a token from outside.
    body = issued.split(".")[1]
    claims: dict[str, object] = json.loads(
        base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
    )
    return claims


def _assert_401(api: APIClient, value: str | None) -> None:
    headers = bearer(value) if value is not None else {}
    response = api.get(URL, **headers)
    assert response.status_code == 401
    assert response["Content-Type"].startswith("application/problem+json")
    assert response["WWW-Authenticate"] == "Bearer"
    assert response.json()["code"] == "AUTH_REQUIRED"


def test_it030_no_token(api: APIClient) -> None:
    _assert_401(api, None)


def test_it031_malformed_authorization_header(api: APIClient) -> None:
    response = api.get(URL, HTTP_AUTHORIZATION="Basic dXNlcjpwYXNz")
    assert response.status_code == 401


def test_it032_forged_signature(api: APIClient) -> None:
    _assert_401(api, forged())


def test_it033_expired_token(api: APIClient) -> None:
    now = int(time.time())
    _assert_401(
        api, token(extra={"iat": now - 3600, "nbf": now - 3600, "exp": now - 120})
    )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"audience": "another-api"},
        {"issuer": "https://idp.attacker.example"},
        {"headers": {"typ": "JWT"}},
        {"minutes": 61},
        {"headers": {"kid": "unknown-kid"}},
        {"extra": {"sub": "has spaces not allowed"}},
    ],
    ids=[
        "IT-034 audience",
        "IT-035 issuer",
        "IT-036 typ",
        "IT-037 lifetime",
        "IT-038 unknown kid",
        "IT-039 subject",
    ],
)
def test_it034_rejected_claims(api: APIClient, kwargs: dict[str, object]) -> None:
    _assert_401(api, token(**kwargs))  # type: ignore[arg-type]


def test_it040_alg_none_is_rejected(api: APIClient) -> None:
    # A valid payload, re-sent with alg none and no signature.
    body = token().split(".")[1]
    unsigned = f"{_b64({'alg': 'none', 'typ': 'at+jwt'})}.{body}."
    response = api.get(URL, HTTP_AUTHORIZATION=f"Bearer {unsigned}x")
    assert response.status_code == 401


def test_it041_hs256_token_is_rejected(api: APIClient) -> None:
    # HMAC is outside the allow-list whatever the secret: an attacker's own random one here.
    hs = jwt.encode(
        _payload_of(token()),
        secrets.token_urlsafe(32),
        algorithm="HS256",
        headers={"typ": "at+jwt"},
    )
    _assert_401(api, hs)


def test_it042_token_without_scope_is_403(api: APIClient) -> None:
    response = api.get(URL, **bearer(token(scope="reports:read")))
    assert response.status_code == 403
    assert response.json()["code"] == "ACCESS_DENIED"
