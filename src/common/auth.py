"""
Module name   : common.auth
Purpose       : Authenticate every API request with the government IdP's JWT access token.
Description   : IdpJwtAuthentication (DRF authentication class) reads "Authorization: Bearer"
                and verifies the token with PyJWT (a maintained library, 3D §4.12 B-1):
                signature against the IdP's key set (JWKS), algorithm allow-list (never
                "none"), typ at+jwt, iss, aud, exp, nbf and iat required, and a lifetime of at
                most AUTH_MAX_TOKEN_AGE_MIN (<= 60 minutes, S3-IAM-04). Any failure is
                AUTH_REQUIRED (401, fail closed, S3-SEC-21); the reason goes to the log only.
                The key set comes from AUTH_JWKS_URL over https (cached, with a timeout) or,
                on a developer machine only, from AUTH_JWKS_FILE (tools/dev_idp.py). The
                service issues and stores no tokens (S3-IAM-01). The caller becomes a
                Principal (subject, client, scopes) with no database user behind it.
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 SEC-01      Requirements : REQ-TBD
Unit tests    : src/common/tests/test_units.py (UT-100, UT-101); tests/api/test_authentication.py (IT-030..IT-042)
Hard-coding approval : HC-007 (JWKS timeout 5 s, cache 10 min, clock tolerance 30 s)
Security notes: S3-IAM-01, S3-IAM-02, S3-IAM-03, S3-IAM-04, S3-SEC-21
Sample execute: IdpJwtAuthentication().authenticate(request)  # -> (Principal, claims) or None

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol

import jwt
from django.conf import settings
from rest_framework.authentication import BaseAuthentication
from rest_framework.request import Request

from common.context import bind_principal
from common.errors import ProblemError

JWKS_TIMEOUT_S = 5  # D-14: HC-007
JWKS_CACHE_S = 600  # D-14: HC-007
CLOCK_TOLERANCE_S = 30  # D-14: HC-007
_BEARER = re.compile(r"^Bearer ([A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+)$")
_SUBJECT = re.compile(r"^[A-Za-z0-9._:@|-]{1,64}$")
_TOKEN_TYPES = {"at+jwt", "application/at+jwt"}


@dataclass(frozen=True)
class Principal:
    """The authenticated caller. DRF calls it request.user."""

    subject: str  # IdP subject: the session user passed to every procedure
    client_id: str | None
    scopes: frozenset[str]

    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_anonymous(self) -> bool:
        return False


class KeySource(Protocol):
    def signing_key(self, token: str) -> Any: ...


class FileKeySource:
    """Dev only: a JWKS file written by tools/dev_idp.py (refused elsewhere by common.env)."""

    def __init__(self, path: str) -> None:
        self._path = path

    def signing_key(self, token: str) -> Any:
        data = json.loads(Path(self._path).read_text(encoding="utf-8"))
        kid = jwt.get_unverified_header(token).get("kid")
        for key in jwt.PyJWKSet.from_dict(data).keys:
            if key.key_id == kid:
                return key.key
        raise jwt.InvalidTokenError("unknown kid")


class UrlKeySource:
    """The IdP's published key set over https; PyJWT caches keys and refetches on a new kid."""

    def __init__(self, url: str) -> None:
        self._client = jwt.PyJWKClient(
            url, cache_keys=True, lifespan=JWKS_CACHE_S, timeout=JWKS_TIMEOUT_S
        )

    def signing_key(self, token: str) -> Any:
        return self._client.get_signing_key_from_jwt(token).key


@lru_cache(maxsize=1)
def key_source() -> KeySource:
    auth = settings.SERVICE_CONFIG.auth
    return (
        FileKeySource(auth.jwks_file) if auth.jwks_file else UrlKeySource(auth.jwks_url)
    )


def _fail(reason: str) -> ProblemError:
    return ProblemError("AUTH_REQUIRED", log_reason=reason)


def verify_token(token: str, keys: KeySource) -> dict[str, Any]:
    """Verify a compact JWT and return its claims, or raise ProblemError(AUTH_REQUIRED)."""
    auth = settings.SERVICE_CONFIG.auth
    try:
        header = jwt.get_unverified_header(token)
        if str(header.get("typ", "")).lower() not in _TOKEN_TYPES:
            raise _fail("token_type")
        if header.get("alg") not in auth.algorithms:
            raise _fail("algorithm")
        claims: dict[str, Any] = jwt.decode(
            token,
            keys.signing_key(token),
            algorithms=list(auth.algorithms),
            audience=auth.audience,
            issuer=auth.issuer,
            leeway=CLOCK_TOLERANCE_S,
            options={"require": ["exp", "iat", "iss", "aud", "sub"]},
        )
    except ProblemError:
        raise
    except (jwt.PyJWTError, ValueError, OSError) as exc:
        raise _fail(type(exc).__name__) from None
    if int(claims["exp"]) - int(claims["iat"]) > auth.max_token_age_min * 60:
        raise _fail("token_lifetime")
    if not isinstance(claims["sub"], str) or not _SUBJECT.fullmatch(claims["sub"]):
        raise _fail("subject")
    return claims


def principal_from(claims: dict[str, Any]) -> Principal:
    scope = claims.get("scope", "")
    scopes = frozenset(scope.split()) if isinstance(scope, str) else frozenset()
    client = claims.get("client_id") or claims.get("azp")
    return Principal(
        subject=claims["sub"],
        client_id=str(client)[:64] if client else None,
        scopes=scopes,
    )


class IdpJwtAuthentication(BaseAuthentication):
    """DRF authentication: no header -> anonymous (then 401 by IsAuthenticated)."""

    def authenticate(self, request: Request) -> tuple[Principal, dict[str, Any]] | None:
        header = request.META.get("HTTP_AUTHORIZATION", "")
        if not header:
            return None
        match = _BEARER.fullmatch(header)
        if match is None:
            raise _fail("malformed_authorization_header")
        claims = verify_token(match.group(1), key_source())
        principal = principal_from(claims)
        bind_principal(principal.subject, principal.client_id)
        return principal, claims

    def authenticate_header(self, request: Request) -> str:
        return "Bearer"  # makes DRF answer 401, not 403
