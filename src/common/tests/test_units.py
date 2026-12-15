"""Unit tests for middleware helpers, throttling and the public-endpoint policy (kept from the
kit): request IDs are UUIDs only; traceparent parsing; the fixed-window counter and its
headers; the per-user throttle; a broken limit store fails closed."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from django.core.cache import cache as django_cache
from django.http import HttpResponse
from django.test import RequestFactory

from common.errors import ProblemError
from common.middleware import (
    PreAuthRateLimitMiddleware,
    request_id_from,
    trace_id_from,
)
from common.permissions import PublicEndpoint
from common.throttling import (
    DECISION_ATTR,
    Decision,
    FixedWindow,
    UserRateThrottle,
    remember,
)

pytestmark = pytest.mark.fr("FR-001")

UUID = "6f1c9a52-3b0e-4b8e-9a63-2d1f0c7e4b11"


def test_ut020_request_id_only_from_a_uuid() -> None:
    assert request_id_from(UUID.upper()) == UUID
    assert request_id_from("abc") != "abc"
    assert len(request_id_from(None)) == 36


def test_ut021_traceparent() -> None:
    trace = "4bf92f3577b34da6a3ce929d0e0e4736"
    assert trace_id_from(f"00-{trace}-00f067aa0ba902b7-01") == trace
    assert trace_id_from(f"00-{'0' * 32}-00f067aa0ba902b7-01") is None
    assert trace_id_from("garbage") is None


def test_ut130_fixed_window_counts_and_resets() -> None:
    window = FixedWindow()
    first = window.hit("user:a", 2, now=120.0)
    second = window.hit("user:a", 2, now=130.0)
    third = window.hit("user:a", 2, now=150.0)
    assert (first.allowed, second.allowed, third.allowed) == (True, True, False)
    assert third.remaining == 0
    assert third.reset_s == 30
    assert window.hit("user:a", 2, now=181.0).allowed  # next minute


def test_ut132_limit_store_failure_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(*_args: Any, **_kwargs: Any) -> None:
        raise ConnectionError("cache down")

    monkeypatch.setattr(django_cache, "add", broken)
    with pytest.raises(ProblemError) as caught:
        FixedWindow().hit("user:a", 2)
    assert caught.value.code == "MAINTENANCE"
    response = PreAuthRateLimitMiddleware(lambda _r: HttpResponse())(
        RequestFactory().get("/admin/login/")
    )
    assert response.status_code == 503
    assert response["Content-Type"] == "application/problem+json"


def test_ut133_paths_outside_the_limit_are_untouched() -> None:
    response = PreAuthRateLimitMiddleware(lambda _r: HttpResponse("ok"))(
        RequestFactory().get("/health/live")
    )
    assert response.content == b"ok"


def test_ut131_tightest_decision_is_kept() -> None:
    request = RequestFactory().get("/")
    remember(request, Decision(True, 1000, 999, 10))
    remember(request, Decision(True, 100, 99, 10))
    remember(request, Decision(True, 1000, 998, 10))
    assert getattr(request, DECISION_ATTR).limit == 100


def _drf_request(user: object) -> Any:
    return SimpleNamespace(user=user, _request=RequestFactory().get("/api/x"))


def test_ut134_user_throttle_counts_signed_in_users_only() -> None:
    throttle = UserRateThrottle()
    anonymous = SimpleNamespace(is_authenticated=False, pk=None)
    assert throttle.allow_request(_drf_request(anonymous), None)  # type: ignore[arg-type]
    assert throttle.wait() is None
    staff = SimpleNamespace(is_authenticated=True, pk=7)
    assert throttle.allow_request(_drf_request(staff), None)  # type: ignore[arg-type]
    assert throttle.wait() is not None


def test_ut121_public_endpoint_needs_a_reason() -> None:
    probe: Any = SimpleNamespace(public_reason="probe")
    request: Any = SimpleNamespace(user=None)
    assert PublicEndpoint().has_permission(request, probe)
    assert not PublicEndpoint().has_permission(request, SimpleNamespace())  # type: ignore[arg-type]
