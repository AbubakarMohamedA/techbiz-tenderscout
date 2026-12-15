"""
Module name   : tests.api.test_route_authorisation
Purpose       : Deny by default, checked on every route (IT-100..IT-103).
Description   : Walks the URL resolver and fails any view whose permission classes are only
                the defaults, or which declares no required scopes, unless it is on the
                reviewed public list with a public_reason (3D §5.3.5 "Deny by default", §6
                step 3; S3-SEC-12). Also proves ScopePolicy refuses a view that forgot to
                declare its scopes, at runtime.
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 SEC-02      Requirements : REQ-TBD
Unit tests    : (this file)
Hard-coding approval : none
Sample execute: .venv/bin/pytest tests/api/test_route_authorisation.py

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from django.urls import URLPattern, URLResolver, get_resolver
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.settings import api_settings
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView

from common.permissions import PublicEndpoint
from tests.support.tokens import bearer, token

PUBLIC_ROUTES = {"health/live", "health/ready"}  # the reviewed public list (S3-SEC-12)


def _routes(patterns: list[Any], prefix: str = "") -> Iterator[tuple[str, Any]]:
    for entry in patterns:
        if isinstance(entry, URLResolver):
            yield from _routes(entry.url_patterns, prefix + str(entry.pattern))
        elif isinstance(entry, URLPattern):
            yield prefix + str(entry.pattern), entry.callback


def test_it100_every_route_declares_authorisation() -> None:
    defaults = list(api_settings.DEFAULT_PERMISSION_CLASSES)
    seen = []
    for route, callback in _routes(get_resolver().url_patterns):
        view = getattr(callback, "view_class", None)
        assert view is not None and issubclass(view, APIView), (
            f"{route} is not a DRF view"
        )
        seen.append(route)
        if route in PUBLIC_ROUTES:
            assert view.permission_classes == [PublicEndpoint]
            assert getattr(view, "public_reason", "")
            continue
        assert list(view.permission_classes) != defaults, (
            f"{route} uses only the defaults"
        )
        assert getattr(view, "required_scopes", ()), (
            f"{route} declares no required_scopes"
        )
    assert set(seen) >= PUBLIC_ROUTES


def test_it101_public_list_is_only_the_probes() -> None:
    public = {
        route
        for route, cb in _routes(get_resolver().url_patterns)
        if PublicEndpoint in cb.view_class.permission_classes
    }
    assert public == PUBLIC_ROUTES


class _Forgetful(APIView):
    """A view that forgot required_scopes: must be refused even with a valid token."""

    versioning_class = None

    def get(self, request: Request) -> Response:
        return Response({"leak": True})


def test_it102_scope_policy_refuses_a_view_without_scopes() -> None:
    request = APIRequestFactory().get("/x", **bearer(token()))
    response = _Forgetful.as_view()(request)
    assert response.status_code == 403


def test_it103_public_endpoint_needs_a_reason() -> None:
    class _NoReason(APIView):
        permission_classes = [PublicEndpoint]
        authentication_classes: list[type] = []
        versioning_class = None

        def get(self, request: Request) -> Response:
            return Response({})

    response = _NoReason.as_view()(APIRequestFactory().get("/y"))
    assert response.status_code in (401, 403)
