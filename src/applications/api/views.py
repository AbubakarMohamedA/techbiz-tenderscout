"""
Module name   : applications.api.views
Purpose       : GET /api/v1/applications: the signed-in citizen's applications, newest first.
Description   : Thin view (3D §5.3.2): permissions (IsAuthenticated, ScopePolicy with scope
                applications:read, CanListOwnApplications) -> throttles (per client, per
                user) -> ListApplicationsQuery (unknown and repeated parameters refused) ->
                list_my_applications() -> explicit output serializer with ICTA metadata.
                The session user is the token subject; the language comes from
                Accept-Language through LocaleMiddleware (3D §4.8). Errors are raised, never
                built here: common.problems renders them (S3-API-09).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 API-02      Requirements : REQ-TBD
Unit tests    : tests/api/test_applications.py (IT-010..IT-020)
Hard-coding approval : none
Security notes: S3-SEC-11, S3-SEC-12, S3-SEC-13, S3-SEC-16, S3-IAM-03
Sample execute: curl -H "Authorization: Bearer $TOKEN" https://api.example.go.ke/api/v1/applications?limit=20

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

from django.conf import settings
from django.utils.translation import get_language
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from applications.api.permissions import CanListOwnApplications
from applications.api.serializers import ListApplicationsQuery, page_body
from applications.domain import SessionContext
from applications.repositories import get_repository
from applications.services.list_my_applications import list_my_applications
from common.auth import Principal
from common.context import current_request_id
from common.errors import ProblemError
from common.permissions import ScopePolicy
from common.throttling import ClientRateThrottle, UserRateThrottle


class MyApplicationsView(APIView):
    required_scopes = ("applications:read",)
    permission_classes = [IsAuthenticated, ScopePolicy, CanListOwnApplications]
    throttle_classes = [ClientRateThrottle, UserRateThrottle]

    def get(self, request: Request, version: str) -> Response:
        limits = settings.SERVICE_CONFIG.limits
        query = ListApplicationsQuery(
            data=request.query_params, max_limit=limits.page_size_max
        )
        query.is_valid(raise_exception=True)
        principal = request.user
        if not isinstance(principal, Principal):  # the permissions above guarantee it
            raise ProblemError("AUTH_REQUIRED", log_reason="no_principal")
        ctx = SessionContext(
            user_id=principal.subject,
            correlation_id=current_request_id(),
            language="sw" if get_language() == "sw" else "en",
        )
        page = list_my_applications(
            get_repository(),
            ctx,
            limit=query.validated_data.get("limit", limits.page_size_default),
            cursor=query.validated_data.get("cursor"),
            max_limit=limits.page_size_max,
        )
        return Response(page_body(page))
