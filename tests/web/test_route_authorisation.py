"""Deny by default, checked on every route (kept from the kit, adapted to Django login).

Every route is either the admin (Django's staff login) or a DRF view. DRF views are staff-only
by default; only the reviewed public list (the health probes) may opt out, with a reason.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from django.urls import URLPattern, URLResolver, get_resolver
from rest_framework.permissions import IsAdminUser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.settings import api_settings
from rest_framework.test import APIRequestFactory, force_authenticate
from rest_framework.views import APIView

from common.permissions import PublicEndpoint
from tenderscout.db.models import User

pytestmark = pytest.mark.fr("FR-001")

PUBLIC_ROUTES = {"health/live", "health/ready"}  # the reviewed public list


def _routes(patterns: list[Any], prefix: str = "") -> Iterator[tuple[str, Any]]:
    for entry in patterns:
        if isinstance(entry, URLResolver):
            yield from _routes(entry.url_patterns, prefix + str(entry.pattern))
        elif isinstance(entry, URLPattern):
            yield prefix + str(entry.pattern), entry.callback


def test_default_policy_is_staff_only() -> None:
    assert list(api_settings.DEFAULT_PERMISSION_CLASSES) == [IsAdminUser]


def test_every_route_is_admin_or_a_drf_view_with_a_policy() -> None:
    seen = []
    for route, callback in _routes(get_resolver().url_patterns):
        if route.startswith("admin/"):
            continue  # django.contrib.admin: staff login (tests/web/test_admin.py)
        view = getattr(callback, "view_class", None)
        assert view is not None and issubclass(view, APIView), f"{route} is not DRF"
        seen.append(route)
        if route in PUBLIC_ROUTES:
            assert view.permission_classes == [PublicEndpoint]
            assert getattr(view, "public_reason", "")
        else:
            assert PublicEndpoint not in view.permission_classes, route
    assert set(seen) >= PUBLIC_ROUTES


def test_public_list_is_only_the_probes() -> None:
    public = {
        route
        for route, cb in _routes(get_resolver().url_patterns)
        if not route.startswith("admin/")
        and PublicEndpoint in cb.view_class.permission_classes
    }
    assert public == PUBLIC_ROUTES


class _Plain(APIView):
    """A view that declares nothing: the defaults must refuse anyone but staff."""

    def get(self, request: Request) -> Response:
        return Response({"leak": True})


def test_a_view_that_declares_nothing_refuses_anonymous_and_non_staff() -> None:
    factory = APIRequestFactory()
    assert _Plain.as_view()(factory.get("/x")).status_code in (401, 403)
    request = factory.get("/x")
    force_authenticate(request, user=User(pk=1, username="member", is_staff=False))
    assert _Plain.as_view()(request).status_code == 403
    request = factory.get("/x")
    force_authenticate(request, user=User(pk=2, username="staff", is_staff=True))
    assert _Plain.as_view()(request).status_code == 200


def test_public_endpoint_needs_a_reason() -> None:
    class _NoReason(APIView):
        permission_classes = [PublicEndpoint]
        authentication_classes: list[type] = []

        def get(self, request: Request) -> Response:
            return Response({})

    response = _NoReason.as_view()(APIRequestFactory().get("/y"))
    assert response.status_code in (401, 403)
