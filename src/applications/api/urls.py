"""
Module name   : applications.api.urls
Purpose       : Routes of the applications context, mounted under /api/<version>/ by config.urls.
Description   : Lower-case kebab-case plural paths, no trailing slash (3D §4.3; S3-API-08).
                The version segment is checked by DRF's URLPathVersioning against
                ALLOWED_VERSIONS (3D §5.3.4; S3-API-13).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 API-02      Requirements : REQ-TBD
Unit tests    : tests/api/test_contract_routes.py (IT-110, IT-111)
Hard-coding approval : none
Security notes: S3-API-08, S3-API-13
Sample execute: reverse("applications:list", kwargs={"version": "v1"})

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from django.urls import path

from applications.api.views import MyApplicationsView

app_name = "applications"
urlpatterns = [
    path("applications", MyApplicationsView.as_view(), name="list"),
]
