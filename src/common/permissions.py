"""
Module name   : common.permissions
Purpose       : Deny by default: the project's policy class in DEFAULT_PERMISSION_CLASSES.
Description   : DRF allows unrestricted access when no permission is set (DRF Permissions.pdf,
                p.3), so settings put IsAuthenticated and ScopePolicy on every view (3D §5.3.5;
                S3-SEC-12). ScopePolicy refuses any view that does not declare the scopes it
                needs in `required_scopes`, and any caller whose token lacks one of them
                (S3-IAM-03). Public endpoints (health probes) replace the classes with
                PublicEndpoint and name a reason in `public_reason`; the URL-resolver test
                (IT-100) fails any route that has neither (3D §6 step 3 "Framework checks").
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 SEC-02      Requirements : REQ-TBD
Unit tests    : src/common/tests/test_units.py (UT-120, UT-121); tests/api/test_route_authorisation.py (IT-100..IT-103)
Hard-coding approval : none
Security notes: S3-SEC-12, S3-IAM-03
Sample execute: class MyView(APIView): required_scopes = ("applications:read",)

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from rest_framework.permissions import BasePermission
from rest_framework.request import Request

from common.auth import Principal
from common.logging import log_event

if TYPE_CHECKING:  # DRF imports this module while loading rest_framework.views
    from rest_framework.views import APIView

logger = logging.getLogger("citizen_api.security")


class ScopePolicy(BasePermission):
    """Refuse unless the view declares required scopes and the token carries all of them."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        required = getattr(view, "required_scopes", None)
        if not isinstance(required, tuple) or not required:
            log_event(
                logger,
                "security.route_without_policy",
                level=logging.ERROR,
                route=type(view).__name__,
            )
            return False
        user = request.user
        if not isinstance(user, Principal):
            return False
        missing = [s for s in required if s not in user.scopes]
        if missing:
            log_event(
                logger,
                "security.scope_missing",
                level=logging.WARNING,
                scope=missing,
                route=type(view).__name__,
            )
            return False
        return True


class PublicEndpoint(BasePermission):
    """For the reviewed public list only (health probes). The view must give public_reason."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        return bool(getattr(view, "public_reason", ""))
