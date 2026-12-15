"""
Module name   : common.http
Purpose       : Small HTTP helpers shared by every view: JSON-only negotiation and ICTA metadata.
Description   : JsonOnlyNegotiation always picks the JSON renderer and JSON parser, so the
                browsable API and form parsers are never offered and an odd Accept header
                cannot produce a 406 outside the error catalogue (3D §4.12 B-4, B-11;
                S3-SEC-20). envelope_metadata() is the ICTA "metadata" member of every success
                body: requestId, timestamp (UTC) and sourceSystem (S3-API-15).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 API-01      Requirements : REQ-TBD
Unit tests    : tests/api/test_http_rules.py (IT-060..IT-071)
Hard-coding approval : none
Security notes: S3-API-15, S3-SEC-20
Sample execute: envelope_metadata()  # {"requestId": "...", "timestamp": "...", "sourceSystem": "..."}

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from django.conf import settings
from rest_framework.negotiation import BaseContentNegotiation
from rest_framework.parsers import BaseParser
from rest_framework.renderers import BaseRenderer
from rest_framework.request import Request

from common.context import current_request_id
from common.problems import utc_timestamp


class JsonOnlyNegotiation(BaseContentNegotiation):
    """Ignore the client's Accept header: this API speaks JSON only."""

    def select_parser(
        self, request: Request, parsers: Iterable[BaseParser]
    ) -> BaseParser | None:
        for parser in parsers:
            if parser.media_type == request.content_type.split(";")[0].strip():
                return parser
        return None

    def select_renderer(
        self,
        request: Request,
        renderers: Iterable[BaseRenderer],
        format_suffix: str | None = None,
    ) -> tuple[BaseRenderer, str]:
        renderer = next(iter(renderers))
        return renderer, renderer.media_type


def envelope_metadata() -> dict[str, Any]:
    return {
        "requestId": current_request_id(),
        "timestamp": utc_timestamp(),
        "sourceSystem": settings.SERVICE_CONFIG.source_system,
    }
