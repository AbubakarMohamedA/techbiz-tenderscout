"""
Module name   : health.urls
Purpose       : Routes of the health probes, mounted at /health/ by config.urls.
Description   : /health/live and /health/ready (S3-API-18). Not exposed through the public
                gateway (3D §4.12 B-10).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 OPS-01      Requirements : REQ-TBD
Unit tests    : tests/api/test_health.py (IT-001..IT-004)
Hard-coding approval : none
Security notes: S3-API-18
Sample execute: reverse("health:ready")

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from django.urls import path

from health.views import LiveView, ReadyView

app_name = "health"
urlpatterns = [
    path("live", LiveView.as_view(), name="live"),
    path("ready", ReadyView.as_view(), name="ready"),
]
