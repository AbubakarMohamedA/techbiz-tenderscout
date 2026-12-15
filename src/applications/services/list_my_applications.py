"""
Module name   : applications.services.list_my_applications
Purpose       : Application service: one page of the signed-in citizen's applications.
Description   : Decodes the cursor, asks the repository for page size + 1 rows (the extra
                row tells whether another page exists), and returns the page with the next
                cursor. The caller's identity comes only from the verified token: the
                session user is the token subject, never a request field (S3-SEC-11; 3D §4.12
                B-3). The page size is checked against the configured maximum (S3-API-16).
                Read-only, so no transaction or on_commit work is needed (3D §5.3.3).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 SVC-01      Requirements : REQ-TBD
Unit tests    : src/applications/tests/test_applications_units.py (UT-150..UT-152)
Hard-coding approval : none (limits from configuration, HC-001)
Security notes: S3-SEC-11, S3-API-16
Sample execute: list_my_applications(repo, ctx, limit=20, cursor=None, max_limit=100)

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

from applications.domain import ApplicationPage, SessionContext
from applications.repositories import ApplicationRepository
from applications.services.page_cursor import decode_cursor, encode_cursor
from common.errors import ProblemDetail, ProblemError


def list_my_applications(
    repository: ApplicationRepository,
    ctx: SessionContext,
    *,
    limit: int,
    cursor: str | None,
    max_limit: int,
) -> ApplicationPage:
    if not 1 <= limit <= max_limit:
        raise ProblemError("VALIDATION_ERROR", [ProblemDetail("limit", "out_of_range")])
    after = decode_cursor(cursor) if cursor else None
    rows = repository.list_by_applicant(ctx, limit + 1, after)
    items = tuple(rows[:limit])
    next_cursor = encode_cursor(items[-1].position) if len(rows) > limit else None
    return ApplicationPage(items=items, limit=limit, next_cursor=next_cursor)
