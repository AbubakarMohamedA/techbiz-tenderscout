"""The one error catalogue: code -> HTTP status, problem type slug, title.

Codes are upper snake case English and never reused for another meaning. ProblemError carries
a code, optional field details and a log-only reason; common.problems renders it as RFC 9457
Problem Details. The submitted value is never echoed in details.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal

ErrorCode = Literal[
    "VALIDATION_ERROR",
    "MALFORMED_REQUEST",
    "AUTH_REQUIRED",
    "ACCESS_DENIED",
    "RESOURCE_NOT_FOUND",
    "METHOD_NOT_ALLOWED",
    "PAYLOAD_TOO_LARGE",
    "UNSUPPORTED_MEDIA_TYPE",
    "RATE_LIMITED",
    "SERVER_ERROR",
    "MAINTENANCE",
]


@dataclass(frozen=True)
class CatalogueEntry:
    status: int
    slug: str
    title: str


CATALOGUE: Final[dict[ErrorCode, CatalogueEntry]] = {
    "VALIDATION_ERROR": CatalogueEntry(
        422, "validation-error", "Some fields in the request are not valid."
    ),
    "MALFORMED_REQUEST": CatalogueEntry(
        400, "malformed-request", "The request could not be read."
    ),
    "AUTH_REQUIRED": CatalogueEntry(401, "auth-required", "Sign in again to continue."),
    "ACCESS_DENIED": CatalogueEntry(
        403, "access-denied", "You do not have permission to do this."
    ),
    "RESOURCE_NOT_FOUND": CatalogueEntry(
        404, "resource-not-found", "The requested resource was not found."
    ),
    "METHOD_NOT_ALLOWED": CatalogueEntry(
        405, "method-not-allowed", "This action is not allowed here."
    ),
    "PAYLOAD_TOO_LARGE": CatalogueEntry(
        413, "payload-too-large", "The request is too large."
    ),
    "UNSUPPORTED_MEDIA_TYPE": CatalogueEntry(
        415, "unsupported-media-type", "The request format is not supported."
    ),
    "RATE_LIMITED": CatalogueEntry(
        429, "rate-limited", "Too many requests. Wait a moment and try again."
    ),
    "SERVER_ERROR": CatalogueEntry(
        500,
        "server-error",
        "Something went wrong on our side. "
        "Quote the request ID if you contact support.",
    ),
    "MAINTENANCE": CatalogueEntry(
        503,
        "maintenance",
        "The service is not available right now. Try again later.",
    ),
}


@dataclass(frozen=True)
class ProblemDetail:
    """One failed rule. `issue` is a lower snake case rule name, never the value."""

    field: str
    issue: str


class ProblemError(Exception):
    """An expected failure with a catalogue code. `log_reason` goes to the log only."""

    def __init__(
        self,
        code: ErrorCode,
        details: tuple[ProblemDetail, ...] | list[ProblemDetail] = (),
        *,
        log_reason: str | None = None,
    ) -> None:
        super().__init__(code)
        self.code: ErrorCode = code
        self.details = tuple(details)
        self.log_reason = log_reason
