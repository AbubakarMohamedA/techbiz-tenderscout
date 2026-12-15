"""
Module name   : common.tests.test_problems
Purpose       : Unit tests for the error catalogue and the Problem Details handler (UT-060..UT-065).
Description   : Each exception class maps to its catalogue code and status; validation
                details carry rule names only; the Django-level handlers render the same
                body; titles are localised (3D §4.5; S3-API-09, S3-SEC-21).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 ERR-01      Requirements : REQ-TBD
Unit tests    : (this file)
Hard-coding approval : none
Sample execute: .venv/bin/pytest src/common/tests/test_problems.py

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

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
from django.utils import translation
from rest_framework import exceptions as drf

from common.errors import CATALOGUE, ProblemDetail, ProblemError
from common.problems import (
    handler400,
    handler403,
    handler404,
    handler500,
    problem_exception_handler,
)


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
    assert "500" not in json.dumps(body)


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


def test_ut065_every_title_has_kiswahili() -> None:
    for entry in CATALOGUE.values():
        english = str(entry.title)
        with translation.override("sw"):
            assert str(entry.title) != english
