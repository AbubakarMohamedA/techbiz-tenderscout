"""
Module name   : common.errors
Purpose       : The service's one error catalogue: code -> HTTP status, problem type slug, title.
Description   : Codes are upper snake case English and never reused for another meaning
                (3D §4.3, §4.5; Std p.146). Titles are marked for translation with
                gettext_lazy; the Kiswahili text is in common/locale/sw (3D §4.8, §5.3.9).
                ProblemError carries a code, optional field details and a log-only reason;
                common.problems renders it as RFC 9457 Problem Details (S3-API-09). The
                submitted value is never echoed in details (S3-SEC-21).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 ERR-01      Requirements : REQ-TBD
Unit tests    : src/common/tests/test_problems.py (UT-060..UT-065)
Hard-coding approval : none (protocol values: HTTP status codes)
Security notes: S3-API-09, S3-SEC-21
Sample execute: raise ProblemError("VALIDATION_ERROR", [ProblemDetail("limit", "max_value")])

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal

from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _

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
    title: Promise  # lazy: translated when the response is rendered


CATALOGUE: Final[dict[ErrorCode, CatalogueEntry]] = {
    "VALIDATION_ERROR": CatalogueEntry(
        422, "validation-error", _("Some fields in the request are not valid.")
    ),
    "MALFORMED_REQUEST": CatalogueEntry(
        400, "malformed-request", _("The request could not be read.")
    ),
    "AUTH_REQUIRED": CatalogueEntry(
        401, "auth-required", _("Sign in again to continue.")
    ),
    "ACCESS_DENIED": CatalogueEntry(
        403, "access-denied", _("You do not have permission to do this.")
    ),
    "RESOURCE_NOT_FOUND": CatalogueEntry(
        404, "resource-not-found", _("The requested resource was not found.")
    ),
    "METHOD_NOT_ALLOWED": CatalogueEntry(
        405, "method-not-allowed", _("This action is not allowed here.")
    ),
    "PAYLOAD_TOO_LARGE": CatalogueEntry(
        413, "payload-too-large", _("The request is too large.")
    ),
    "UNSUPPORTED_MEDIA_TYPE": CatalogueEntry(
        415, "unsupported-media-type", _("The request format is not supported.")
    ),
    "RATE_LIMITED": CatalogueEntry(
        429, "rate-limited", _("Too many requests. Wait a moment and try again.")
    ),
    "SERVER_ERROR": CatalogueEntry(
        500,
        "server-error",
        _(
            "Something went wrong on our side. "
            "Quote the request ID if you contact support."
        ),
    ),
    "MAINTENANCE": CatalogueEntry(
        503,
        "maintenance",
        _("The service is not available right now. Try again later."),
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


class DatabaseUnavailable(ProblemError):
    """The database cannot be reached or is overloaded: 503 MAINTENANCE (3D §4.5)."""

    def __init__(self, sql_state: str | None) -> None:
        super().__init__("MAINTENANCE", log_reason="database_unavailable")
        self.sql_state = sql_state
