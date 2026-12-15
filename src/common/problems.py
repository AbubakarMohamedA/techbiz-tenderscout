"""The one error handler: every failure outside the admin pages becomes Problem Details.

problem_exception_handler is DRF's EXCEPTION_HANDLER: it maps ProblemError and DRF/Django
exceptions to the catalogue in common.errors and renders application/problem+json with code,
requestId and timestamp (RFC 9457). Anything unexpected becomes 500 SERVER_ERROR with no stack
trace, SQL or class name. handler400/403/404/500 do the same for errors raised outside DRF
views (unknown routes, bad Host header, body too large). Security events are logged with a
fixed vocabulary.
"""

from __future__ import annotations

import logging
import re
from datetime import UTC, datetime
from typing import Any

from django.core.exceptions import (
    PermissionDenied,
    RequestDataTooBig,
    TooManyFieldsSent,
)
from django.http import Http404, HttpRequest, HttpResponse, JsonResponse
from rest_framework import exceptions as drf

from common.context import current_request_id
from common.errors import (
    CATALOGUE,
    ErrorCode,
    ProblemDetail,
    ProblemError,
)
from common.logging import log_event

logger = logging.getLogger("tenderscout.problems")
PROBLEM_CONTENT_TYPE = "application/problem+json"
_ISSUE = re.compile(r"[^a-z_]")

_SECURITY_EVENTS: dict[ErrorCode, str] = {
    "AUTH_REQUIRED": "security.authentication_failed",
    "ACCESS_DENIED": "security.access_denied",
    "VALIDATION_ERROR": "security.validation_failed",
    "MALFORMED_REQUEST": "security.validation_failed",
    "PAYLOAD_TOO_LARGE": "security.validation_failed",
    "RATE_LIMITED": "security.rate_limited",
}


def utc_timestamp() -> str:
    """RFC 3339 UTC with milliseconds."""
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def problem_body(
    code: ErrorCode, details: tuple[ProblemDetail, ...] = ()
) -> dict[str, Any]:
    entry = CATALOGUE[code]
    body: dict[str, Any] = {
        "type": f"/problems/{entry.slug}",  # relative reference (RFC 9457 §3.1.1)
        "title": str(entry.title),
        "status": entry.status,
        "code": code,
        "requestId": current_request_id(),
        "timestamp": utc_timestamp(),
    }
    if details:
        body["details"] = [{"field": d.field, "issue": d.issue} for d in details]
    return body


def problem_response(
    code: ErrorCode,
    details: tuple[ProblemDetail, ...] = (),
    *,
    retry_after: int | None = None,
) -> JsonResponse:
    """A Problem Details response; used by the DRF handler and the Django handlers."""
    response = JsonResponse(
        problem_body(code, details),
        status=CATALOGUE[code].status,
        content_type=PROBLEM_CONTENT_TYPE,
        json_dumps_params={"ensure_ascii": False, "separators": (",", ":")},
    )
    if retry_after is not None:
        response["Retry-After"] = str(retry_after)
    return response


def _issue(code: object) -> str:
    text = _ISSUE.sub("_", str(code).lower())[:40]
    return text or "invalid"


def _flatten(detail: object, prefix: str = "") -> list[ProblemDetail]:
    """DRF ValidationError detail -> field/issue pairs (rule names only, never values)."""
    if isinstance(detail, dict):
        out: list[ProblemDetail] = []
        for key, value in detail.items():
            name = key if key != "non_field_errors" else "request"
            out += _flatten(value, f"{prefix}.{name}" if prefix else str(name))
        return out
    if isinstance(detail, list):
        return [d for item in detail for d in _flatten(item, prefix)]
    return [
        ProblemDetail(prefix or "request", _issue(getattr(detail, "code", "invalid")))
    ]


def _classify(exc: BaseException) -> tuple[ErrorCode, tuple[ProblemDetail, ...]]:
    """Map an exception to a catalogue code. Order matters: most specific first."""
    simple: list[tuple[type[BaseException], ErrorCode]] = [
        (drf.NotAuthenticated, "AUTH_REQUIRED"),
        (drf.AuthenticationFailed, "AUTH_REQUIRED"),
        (drf.PermissionDenied, "ACCESS_DENIED"),
        (PermissionDenied, "ACCESS_DENIED"),
        (drf.NotFound, "RESOURCE_NOT_FOUND"),
        (Http404, "RESOURCE_NOT_FOUND"),
        (drf.MethodNotAllowed, "METHOD_NOT_ALLOWED"),
        (drf.UnsupportedMediaType, "UNSUPPORTED_MEDIA_TYPE"),
        (drf.Throttled, "RATE_LIMITED"),
        (drf.ParseError, "MALFORMED_REQUEST"),
        (RequestDataTooBig, "PAYLOAD_TOO_LARGE"),
        (TooManyFieldsSent, "PAYLOAD_TOO_LARGE"),
    ]
    if isinstance(exc, ProblemError):
        return exc.code, exc.details
    if isinstance(exc, drf.ValidationError):
        return "VALIDATION_ERROR", tuple(_flatten(exc.detail))
    for kind, code in simple:
        if isinstance(exc, kind):
            return code, ()
    return "SERVER_ERROR", ()


def _log(
    code: ErrorCode, exc: BaseException, details: tuple[ProblemDetail, ...]
) -> None:
    reason = exc.log_reason if isinstance(exc, ProblemError) else type(exc).__name__
    if code in _SECURITY_EVENTS:
        log_event(
            logger,
            _SECURITY_EVENTS[code],
            level=logging.WARNING,
            code=code,
            reason=reason,
            fields=[d.field for d in details],
        )
    elif code == "MAINTENANCE":
        log_event(
            logger,
            "dependency.unavailable",
            level=logging.ERROR,
            code=code,
            reason=reason,
        )
    elif code == "SERVER_ERROR":
        log_event(logger, "server.error", level=logging.ERROR, code=code, exc=exc)


def render_exception(exc: BaseException) -> JsonResponse:
    code, details = _classify(exc)
    _log(code, exc, details)
    wait = getattr(exc, "wait", None) if isinstance(exc, drf.Throttled) else None
    retry_after = max(1, int(wait)) if wait is not None else None
    if code == "RATE_LIMITED" and retry_after is None:
        retry_after = 60
    return problem_response(code, details, retry_after=retry_after)


def problem_exception_handler(exc: Exception, context: dict[str, Any]) -> HttpResponse:
    """DRF EXCEPTION_HANDLER: one renderer for every exception raised in a view."""
    return render_exception(exc)


# Django-level handlers (config/urls.py), for errors outside DRF views.
def handler400(
    request: HttpRequest, exception: Exception | None = None
) -> HttpResponse:
    if isinstance(exception, RequestDataTooBig | TooManyFieldsSent):
        return render_exception(exception)
    return render_exception(drf.ParseError())


def handler403(
    request: HttpRequest, exception: Exception | None = None
) -> HttpResponse:
    return render_exception(PermissionDenied())


def handler404(
    request: HttpRequest, exception: Exception | None = None
) -> HttpResponse:
    return problem_response("RESOURCE_NOT_FOUND")


def handler500(request: HttpRequest) -> HttpResponse:
    return problem_response("SERVER_ERROR")
