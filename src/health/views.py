"""Liveness and readiness probes for the reverse proxy and the container runtime.

/health/live answers 200 while the process serves requests. /health/ready opens (or checks) the
database connection and returns 503 with status "fail" when it cannot; the reason goes to the
log only. Both are on the reviewed public list: no login, no throttling, and a public_reason.
"""

from __future__ import annotations

import logging

from django.db import DatabaseError, connections
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from common.http import envelope_metadata
from common.logging import log_event
from common.permissions import PublicEndpoint

logger = logging.getLogger("tenderscout.health")


def database_reachable() -> bool:
    """Open the default connection if needed; raises DatabaseError when it cannot."""
    connections["default"].ensure_connection()
    return True


class _Probe(APIView):
    authentication_classes: list[type] = []
    permission_classes = [PublicEndpoint]
    throttle_classes: list[type] = []
    public_reason = "Probe for the reverse proxy and container runtime"


class LiveView(_Probe):
    def get(self, request: Request) -> Response:
        return Response({"status": "pass", "metadata": envelope_metadata()})


class ReadyView(_Probe):
    def get(self, request: Request) -> Response:
        try:
            ready = database_reachable()
        except DatabaseError as exc:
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
