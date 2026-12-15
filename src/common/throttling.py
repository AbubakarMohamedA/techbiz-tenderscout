"""
Module name   : common.throttling
Purpose       : Rate limits at the ICTA defaults: per IP before sign-in, per client and per user.
Description   : A fixed one-minute window counter in the Django cache (a shared Redis cache in
                every shared environment, so limits hold across processes, 3D §5.3.5).
                ClientRateThrottle (1,000/min per OAuth client) and UserRateThrottle
                (100/min per user) are DRF throttles; ip_limit() is used by the pre-auth
                middleware (1,000/min per address) so token guessing is limited too. The
                framework's example rates are not used [ERP Annex 3 §3.2.4, p.39]; the 20%
                burst is left to the gateway (ADR 0003). The tightest decision is kept on the
                request so the response carries X-RateLimit-* headers (S3-API-12). The client
                address comes from DRF's get_ident(), which honours NUM_PROXIES (3D §5.3.5).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 SEC-03      Requirements : REQ-TBD
Unit tests    : src/common/tests/test_units.py (UT-130..UT-132); tests/api/test_http_rules.py (IT-060..IT-071)
Hard-coding approval : HC-001 (one-minute window; limits from configuration)
Security notes: S3-SEC-16, S3-SEC-17, S3-API-12
Sample execute: FixedWindow().hit("user:citizen-demo-001", limit=100)

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

from django.conf import settings
from django.core.cache import cache
from django.http import HttpRequest
from rest_framework.request import Request
from rest_framework.throttling import BaseThrottle

from common.auth import Principal
from common.errors import ProblemError

if TYPE_CHECKING:  # DRF imports this module while loading rest_framework.views
    from rest_framework.views import APIView

WINDOW_S = 60  # D-14: HC-001
DECISION_ATTR = "_rate_limit_decision"


@dataclass(frozen=True)
class Decision:
    allowed: bool
    limit: int
    remaining: int
    reset_s: int


class FixedWindow:
    """Count hits per key in the current minute. Keys are hashed (no IDs in cache keys)."""

    def hit(self, key: str, limit: int, now: float | None = None) -> Decision:
        moment = time.time() if now is None else now
        window = int(moment // WINDOW_S)
        digest = hashlib.sha256(key.encode()).hexdigest()[:32]
        cache_key = f"rl:{window}:{digest}"
        try:
            count = self._increment(cache_key)
        except Exception as exc:  # any cache failure: refuse, never skip the limit
            raise ProblemError("MAINTENANCE", log_reason="rate_limit_store") from exc
        reset = max(1, int((window + 1) * WINDOW_S - moment))
        return Decision(count <= limit, limit, max(0, limit - count), reset)

    @staticmethod
    def _increment(cache_key: str) -> int:
        cache.add(cache_key, 0, timeout=WINDOW_S + 5)
        try:
            return int(cache.incr(cache_key))
        except ValueError:  # expired between add and incr
            cache.set(cache_key, 1, timeout=WINDOW_S + 5)
            return 1


_counter = FixedWindow()


def remember(request: HttpRequest, decision: Decision) -> None:
    """Keep the tightest decision for the X-RateLimit-* headers."""
    current: Decision | None = getattr(request, DECISION_ATTR, None)
    if current is None or decision.remaining <= current.remaining:
        setattr(request, DECISION_ATTR, decision)


def ip_limit(request: HttpRequest, address: str) -> Decision:
    decision = _counter.hit(f"ip:{address}", settings.SERVICE_CONFIG.limits.ip_per_min)
    remember(request, decision)
    return decision


class _PrincipalThrottle(BaseThrottle):
    """Base for the per-client and per-user throttles."""

    def __init__(self) -> None:
        self._decision: Decision | None = None

    def key_and_limit(self, principal: Principal) -> tuple[str, int] | None:
        raise NotImplementedError

    def allow_request(self, request: Request, view: APIView) -> bool:
        principal = request.user
        if not isinstance(principal, Principal):
            return True  # not signed in: the pre-auth IP limit applies
        key_limit = self.key_and_limit(principal)
        if key_limit is None:
            return True
        self._decision = _counter.hit(*key_limit)
        remember(request._request, self._decision)
        return self._decision.allowed

    def wait(self) -> float | None:
        return float(self._decision.reset_s) if self._decision else None


class ClientRateThrottle(_PrincipalThrottle):
    def key_and_limit(self, principal: Principal) -> tuple[str, int] | None:
        if principal.client_id is None:
            return None
        return (
            f"client:{principal.client_id}",
            settings.SERVICE_CONFIG.limits.client_per_min,
        )


class UserRateThrottle(_PrincipalThrottle):
    def key_and_limit(self, principal: Principal) -> tuple[str, int] | None:
        return f"user:{principal.subject}", settings.SERVICE_CONFIG.limits.user_per_min
