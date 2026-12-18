"""Unit tests for the error catalogue and the Problem Details handler (kept from the kit):
each exception maps to its catalogue code and status; validation details carry rule names
only; the Django-level handlers render the same body."""

from __future__ import annotations

import json

import pytest
from django.core.exceptions import (
    PermissionDenied,
    RequestDataTooBig,
    TooManyFieldsSent,
)
from django.http import Http404
from django.test import RequestFactory
from rest_framework import exceptions as drf

from common.errors import CATALOGUE, ProblemDetail, ProblemError
from common.problems import (
    handler400,
    handler403,
    handler404,
    handler500,
    problem_exception_handler,
)

pytestmark = pytest.mark.fr("FR-001")


def _body(response: object) -> dict[str, object]:
    return json.loads(response.content)  # type: ignore[attr-defined, no-any-return]


@pytest.mark.parametrize(
    ("exc", "code", "status"),
    [
        (drf.NotAuthenticated(), "AUTH_REQUIRED", 401),
        (drf.AuthenticationFailed(), "AUTH_REQUIRED", 401),
        (drf.PermissionDenied(), "ACCESS_DENIED", 403),
        (PermissionDenied(), "ACCESS_DENIED", 403),
        (drf.NotFound(), "RESOURCE_NOT_FOUND", 404),
        (Http404(), "RESOURCE_NOT_FOUND", 404),
        (drf.MethodNotAllowed("POST"), "METHOD_NOT_ALLOWED", 405),
        (drf.UnsupportedMediaType("text/xml"), "UNSUPPORTED_MEDIA_TYPE", 415),
        (drf.Throttled(wait=7), "RATE_LIMITED", 429),
        (drf.ParseError(), "MALFORMED_REQUEST", 400),
        (RequestDataTooBig(), "PAYLOAD_TOO_LARGE", 413),
        (ProblemError("MAINTENANCE"), "MAINTENANCE", 503),
        (KeyError("secret"), "SERVER_ERROR", 500),
    ],
)
def test_ut060_exceptions_map_to_the_catalogue(
    exc: Exception, code: str, status: int
) -> None:
    response = problem_exception_handler(exc, {})
    body = _body(response)
    assert response.status_code == status == body["status"]
    assert body["code"] == code
    assert "secret" not in response.content.decode()


def test_ut061_throttled_sets_retry_after() -> None:
    assert problem_exception_handler(drf.Throttled(wait=7.2), {})["Retry-After"] == "8"
    assert problem_exception_handler(drf.Throttled(), {})["Retry-After"] == "60"


def test_ut062_validation_details_name_fields_and_rules_only() -> None:
    error = drf.ValidationError(
        {
            "limit": [drf.ErrorDetail("too big: 500", code="max_value")],
            "non_field_errors": [drf.ErrorDetail("x", code="Weird-Code!")],
            "nested": {"inner": [drf.ErrorDetail("x", code="required")]},
        }
    )
    body = _body(problem_exception_handler(error, {}))
    assert body["details"] == [
        {"field": "limit", "issue": "max_value"},
        {"field": "request", "issue": "weird_code_"},
        {"field": "nested.inner", "issue": "required"},
    ]
    # The message text, not "500": a random request ID may contain those digits.
    assert "too big" not in json.dumps(body)


def test_ut063_problem_error_details() -> None:
    body = _body(
        problem_exception_handler(
            ProblemError(
                "VALIDATION_ERROR", [ProblemDetail("cursor", "invalid_cursor")]
            ),
            {},
        )
    )
    assert body["details"] == [{"field": "cursor", "issue": "invalid_cursor"}]


def test_ut064_django_handlers_render_problems() -> None:
    request = RequestFactory().get("/x")
    assert (
        _body(handler400(request, TooManyFieldsSent()))["code"] == "PAYLOAD_TOO_LARGE"
    )
    assert _body(handler400(request, ValueError()))["code"] == "MALFORMED_REQUEST"
    assert _body(handler403(request))["code"] == "ACCESS_DENIED"
    assert _body(handler404(request))["code"] == "RESOURCE_NOT_FOUND"
    assert _body(handler500(request))["code"] == "SERVER_ERROR"


def test_ut065_problem_type_is_a_relative_reference() -> None:
    body = _body(problem_exception_handler(drf.NotFound(), {}))
    assert body["type"] == "/problems/resource-not-found"
    assert body["title"] == str(CATALOGUE["RESOURCE_NOT_FOUND"].title)
