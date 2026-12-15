"""
Module name   : applications.api.permissions
Purpose       : Rules for who may read applications, beyond the deny-by-default classes.
Description   : CanListOwnApplications lets a signed-in citizen list applications only as
                themselves: the caller must be a Principal with a subject, which the service
                passes to the procedure as the session user and row filter. DRF does not run
                has_object_permission() on lists (DRF Permissions.pdf, p.3), so the list is
                filtered in the procedure (S3-SEC-11; 3D §5.3.5 "Object-level checks"). A
                future detail view adds an object rule here (has_object_permission comparing
                the record's applicant with the caller) and calls check_object_permissions().
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 SEC-02      Requirements : REQ-TBD
Unit tests    : src/applications/tests/test_applications_units.py (UT-180); tests/api/test_route_authorisation.py (IT-100..IT-103)
Hard-coding approval : none
Security notes: S3-SEC-11, S3-SEC-12
Sample execute: permission_classes = [IsAuthenticated, ScopePolicy, CanListOwnApplications]

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from rest_framework.permissions import BasePermission
from rest_framework.request import Request

from common.auth import Principal

if TYPE_CHECKING:
    from rest_framework.views import APIView


class CanListOwnApplications(BasePermission):
    def has_permission(self, request: Request, view: APIView) -> bool:
        return isinstance(request.user, Principal) and bool(request.user.subject)
