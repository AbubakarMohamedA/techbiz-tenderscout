"""Deny by default for DRF views.

DRF allows unrestricted access when no permission is set, so settings put IsAdminUser (staff
only) on every DRF view. Public endpoints (the health probes) replace it with PublicEndpoint
and name a reason in `public_reason`; the route test (tests/web/test_route_authorisation.py)
fails any other public route.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from rest_framework.permissions import BasePermission
from rest_framework.request import Request

if TYPE_CHECKING:  # DRF imports this module while loading rest_framework.views
    from rest_framework.views import APIView


class PublicEndpoint(BasePermission):
    """For the reviewed public list only (health probes). The view must give public_reason."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        return bool(getattr(view, "public_reason", ""))
