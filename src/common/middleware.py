"""Request ID, trace context, response headers, access log and the pre-auth limit.

RequestContextMiddleware takes the caller's X-Request-ID when it is a UUID (otherwise a new
UUID4), reads the W3C traceparent, puts both in the request context, echoes X-Request-ID, sets
Cache-Control: no-store on every response, adds X-RateLimit-* headers and writes one JSON
access-log line (method, route, status, sizes, duration, masked client address, user ID). It
never logs the query string, headers, cookies or body.
PreAuthRateLimitMiddleware limits the admin and API paths per client address before any
login is checked, so password guessing is limited too.
"""

from __future__ import annotations

import logging
import re
import time
import uuid
from collections.abc import Callable

from django.http import HttpRequest, HttpResponse
from rest_framework.throttling import BaseThrottle

from common.context import RequestContext, reset_context, set_context
from common.errors import ProblemError
from common.logging import log_event, mask_address
from common.problems import problem_response, render_exception
from common.throttling import DECISION_ATTR, Decision, ip_limit

logger = logging.getLogger("tenderscout.access")
LIMITED_PREFIXES = ("/admin/", "/api/")
_TRACEPARENT = re.compile(r"^00-([0-9a-f]{32})-[0-9a-f]{16}-[0-9a-f]{2}$")
_UUID = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)

Handler = Callable[[HttpRequest], HttpResponse]


def request_id_from(value: str | None) -> str:
    """The caller's ID if it is a UUID, otherwise a new UUID4 (never echo free text)."""
    if value and _UUID.fullmatch(value):
        return value.lower()
    return str(uuid.uuid4())


def trace_id_from(value: str | None) -> str | None:
    match = _TRACEPARENT.fullmatch(value or "")
    if match is None or match.group(1) == "0" * 32:
        return None
    return match.group(1)


def client_address(request: HttpRequest) -> str:
    """Client address with DRF's NUM_PROXIES rule (X-Forwarded-For only from trusted hops)."""
    return BaseThrottle().get_ident(request)  # type: ignore[arg-type]


class RequestContextMiddleware:
    def __init__(self, get_response: Handler) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        started = time.perf_counter()
        context = RequestContext(
            request_id=request_id_from(request.headers.get("X-Request-ID")),
            trace_id=trace_id_from(request.headers.get("traceparent")),
        )
        token = set_context(context)
        try:
            response = self.get_response(request)
            self._decorate(request, response, context.request_id)
            self._access_log(request, response, started)
            return response
        finally:
            reset_context(token)

    @staticmethod
    def _decorate(
        request: HttpRequest, response: HttpResponse, request_id: str
    ) -> None:
        response["X-Request-ID"] = request_id
        response["Cache-Control"] = "no-store"
        decision: Decision | None = getattr(request, DECISION_ATTR, None)
        if decision is not None:
            response["X-RateLimit-Limit"] = str(decision.limit)
            response["X-RateLimit-Remaining"] = str(decision.remaining)
            response["X-RateLimit-Reset"] = str(decision.reset_s)

    @staticmethod
    def _access_log(
        request: HttpRequest, response: HttpResponse, started: float
    ) -> None:
        match = getattr(request, "resolver_match", None)
        size = None if response.streaming else len(response.content)
        log_event(
            logger,
            "http.request",
            method=request.method,
            endpoint=f"/{match.route}" if match is not None else "unmatched",
            status=response.status_code,
            durationMs=round((time.perf_counter() - started) * 1000, 1),
            requestBytes=int(request.headers.get("Content-Length") or 0),
            responseBytes=size,
            clientAddress=mask_address(client_address(request)),
            userId=_user_id(request),
        )


def _user_id(request: HttpRequest) -> str | None:
    """The signed-in user's primary key (never the username), if the session has one."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return None
    return str(user.pk)


class PreAuthRateLimitMiddleware:
    """Per-address limit on the admin and API paths, before any login is checked."""

    def __init__(self, get_response: Handler) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if request.path.startswith(LIMITED_PREFIXES):
            try:
                decision = ip_limit(request, client_address(request))
            except ProblemError as exc:  # limit store down: fail closed (503)
                return render_exception(exc)
            if not decision.allowed:
                log_event(
                    logger,
                    "security.rate_limited",
                    level=logging.WARNING,
                    code="RATE_LIMITED",
                    reason="ip",
                )
                return problem_response("RATE_LIMITED", retry_after=decision.reset_s)
        return self.get_response(request)
