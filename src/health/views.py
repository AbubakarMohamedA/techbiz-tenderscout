"""
Module name   : health.views
Purpose       : Liveness and readiness probes for the load balancer (not routed by the gateway).
Description   : /health/live answers 200 while the process serves requests. /health/ready
                calls core.usp_health_ping as the service login (the memory driver always
                answers) and returns 503 with status "fail" when it cannot; the reason goes to
                the log only (S3-API-18; 3D §4.12 B-10). Both are on the reviewed public list:
                no authentication, no throttling, and a public_reason the route test checks.
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 OPS-01      Requirements : REQ-TBD
Unit tests    : tests/api/test_health.py (IT-001..IT-004)
Hard-coding approval : none
Security notes: S3-API-18, S3-SEC-12
Sample execute: curl https://api.example.go.ke/health/ready

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

import logging

from django.db import DatabaseError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from applications.repositories import get_repository
from common.errors import ProblemError
from common.http import envelope_metadata
from common.logging import log_event
from common.permissions import PublicEndpoint

logger = logging.getLogger("citizen_api.health")


class _Probe(APIView):
    authentication_classes: list[type] = []
    permission_classes = [PublicEndpoint]
    throttle_classes: list[type] = []
    versioning_class = None  # outside /api/<version>/
    public_reason = "Load-balancer probe; not routed by the public gateway (S3-API-18)"


class LiveView(_Probe):
    def get(self, request: Request) -> Response:
        return Response({"status": "pass", "metadata": envelope_metadata()})


class ReadyView(_Probe):
    def get(self, request: Request) -> Response:
        try:
            ready = get_repository().ping()
        except (DatabaseError, ProblemError) as exc:
            log_event(
                logger,
                "dependency.unavailable",
                level=logging.ERROR,
                reason="readiness",
                errorName=type(exc).__name__,
            )
            ready = False
        body = {"status": "pass" if ready else "fail", "metadata": envelope_metadata()}
        return Response(body, status=200 if ready else 503)
