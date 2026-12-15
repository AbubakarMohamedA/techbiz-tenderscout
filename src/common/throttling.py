"""Rate limits: per client address before sign-in, and per signed-in user.

A fixed one-minute window counter in the Django cache (the shared Redis cache in staging and
production, so limits hold across processes). UserRateThrottle is a DRF throttle; ip_limit()
is used by the pre-auth middleware so password guessing on the admin login is limited too.
The tightest decision is kept on the request so the response carries X-RateLimit-* headers.
If the cache cannot be reached the request is refused (503), never let through.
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

from common.errors import ProblemError

if TYPE_CHECKING:  # DRF imports this module while loading rest_framework.views
    from rest_framework.views import APIView

WINDOW_S = 60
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
    limit = settings.TENDERSCOUT_ENV.web.ip_per_min
    decision = _counter.hit(f"ip:{address}", limit)
    remember(request, decision)
    return decision


class UserRateThrottle(BaseThrottle):
    """Per signed-in user; anonymous requests are covered by the pre-auth address limit."""

    def __init__(self) -> None:
        self._decision: Decision | None = None

    def allow_request(self, request: Request, view: APIView) -> bool:
        user = request.user
        if not getattr(user, "is_authenticated", False):
            return True
        limit = settings.TENDERSCOUT_ENV.web.user_per_min
        self._decision = _counter.hit(f"user:{user.pk}", limit)
        remember(request._request, self._decision)
        return self._decision.allowed

    def wait(self) -> float | None:
        return float(self._decision.reset_s) if self._decision else None
