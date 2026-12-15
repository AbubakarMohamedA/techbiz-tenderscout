"""Small HTTP helpers for DRF views: JSON-only negotiation and response metadata.

JsonOnlyNegotiation always picks the JSON renderer and parser, so the browsable API and form
parsers are never offered. envelope_metadata() is the "metadata" member of success bodies:
requestId, timestamp (UTC) and sourceSystem.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from rest_framework.negotiation import BaseContentNegotiation
from rest_framework.parsers import BaseParser
from rest_framework.renderers import BaseRenderer
from rest_framework.request import Request

from common.context import current_request_id
from common.problems import utc_timestamp

SOURCE_SYSTEM = "tenderscout"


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
        "sourceSystem": SOURCE_SYSTEM,
    }
