"""
Module name   : config.urls
Purpose       : Root URL configuration: the versioned API and the health probes, nothing else.
Description   : /api/<version>/ for the API (DRF URLPathVersioning; ALLOWED_VERSIONS v1;
                3D §5.3.4; S3-API-13) and /health/ for the probes. No admin site, no
                browsable API, no sample routes (3D §5.3.5 "Admin"; 3D §4.12 B-11; S3-SEC-20).
                handler400/403/404/500 render RFC 9457 Problem Details for errors raised
                outside DRF views (S3-API-09).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 API-01      Requirements : REQ-TBD
Unit tests    : tests/api/test_contract_routes.py (IT-110, IT-111); tests/api/test_route_authorisation.py (IT-100..IT-103)
Hard-coding approval : none
Security notes: S3-API-09, S3-API-13, S3-SEC-20
Sample execute: ROOT_URLCONF = "config.urls"

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from django.urls import include, path

urlpatterns = [
    path("api/<str:version>/", include("applications.api.urls")),
    path("health/", include("health.urls")),
]

handler400 = "common.problems.handler400"
handler403 = "common.problems.handler403"
handler404 = "common.problems.handler404"
handler500 = "common.problems.handler500"
