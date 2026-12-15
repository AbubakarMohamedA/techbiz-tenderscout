"""
Module name   : applications.repositories
Purpose       : Data access for "My applications": stored procedures behind a repository.
Description   : ApplicationRepository is the interface the service depends on (3D §4.4 item 1;
                Course pp.8-9). SqlApplicationRepository calls
                core.usp_application_list_by_applicant and core.usp_health_ping through
                common.db.Procedure with bound parameters and the session information
                (SessionUserId, CorrelationId, BatchRunId; Std Annex 9, p.141). The procedure
                filters by the session user, so a citizen can only ever see their own rows
                (S3-SEC-11). InMemoryApplicationRepository serves the same synthetic rows as
                db/seed/dev_applications.sql for a first run without a database; common.env
                refuses it outside dev (UT-050). get_repository() picks the driver from
                settings.
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 PRC-001, PRC-020   Requirements : REQ-TBD
Unit tests    : src/applications/tests/test_applications_units.py (UT-140..UT-143); tests/integration/test_sql_repository.py (IT-120..IT-126)
Hard-coding approval : none (synthetic data in the memory driver)
Security notes: S3-SEC-06, S3-SEC-11, S3-SEC-23
Sample execute: get_repository().list_by_applicant(ctx, limit=21, after=None)

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

from datetime import UTC, datetime
from functools import lru_cache
from typing import Any, Protocol

from django.conf import settings

from applications.domain import Application, KeysetPosition, SessionContext
from common.db import Procedure

LIST_BY_APPLICANT = Procedure(
    "core.usp_application_list_by_applicant",
    ("application_id", "reference", "service_name", "status", "submitted_at"),
    7,
)
HEALTH_PING = Procedure("core.usp_health_ping", ("ok",), 0)


class ApplicationRepository(Protocol):
    def list_by_applicant(
        self, ctx: SessionContext, limit: int, after: KeysetPosition | None
    ) -> list[Application]: ...

    def ping(self) -> bool: ...


def _to_application(row: dict[str, Any]) -> Application:
    submitted: datetime = row["submitted_at"].astimezone(UTC)
    return Application(
        reference=row["reference"],
        service_name=row["service_name"],
        status=row["status"],
        submitted_at=submitted,
        position=KeysetPosition(submitted, int(row["application_id"])),
    )


class SqlApplicationRepository:
    def list_by_applicant(
        self, ctx: SessionContext, limit: int, after: KeysetPosition | None
    ) -> list[Application]:
        rows = LIST_BY_APPLICANT.fetch_all(
            [
                ctx.user_id,
                ctx.correlation_id,
                ctx.language,
                limit,
                after.submitted_at if after else None,
                after.row_id if after else None,
                ctx.batch_run_id,
            ]
        )
        return [_to_application(row) for row in rows]

    def ping(self) -> bool:
        rows = HEALTH_PING.fetch_all([])
        return bool(rows and rows[0]["ok"] is True)


# Synthetic rows, the same as db/seed/dev_applications.sql (no real personal data).
_SERVICES = {
    "SBP": ("Single business permit", "Kibali cha biashara"),
    "BLD": ("Building permit", "Kibali cha ujenzi"),
}
_DEMO_ROWS = (
    (
        1,
        "APP-2026-100001",
        "citizen-demo-001",
        "SBP",
        "approved",
        "2026-01-15T09:30:00",
    ),
    (
        2,
        "APP-2026-100002",
        "citizen-demo-001",
        "BLD",
        "inReview",
        "2026-03-02T11:00:00",
    ),
    (
        3,
        "APP-2026-100003",
        "citizen-demo-001",
        "SBP",
        "received",
        "2026-05-20T07:45:00",
    ),
    (
        4,
        "APP-2026-100004",
        "citizen-demo-003",
        "BLD",
        "rejected",
        "2026-04-11T13:15:00",
    ),
)


class InMemoryApplicationRepository:
    """Dev-only driver with the same behaviour as the procedure (own rows, newest first)."""

    def list_by_applicant(
        self, ctx: SessionContext, limit: int, after: KeysetPosition | None
    ) -> list[Application]:
        rows = []
        for row_id, reference, applicant, service, status, when in _DEMO_ROWS:
            if applicant != ctx.user_id:
                continue
            submitted = datetime.fromisoformat(when).replace(tzinfo=UTC)
            position = KeysetPosition(submitted, row_id)
            key = (submitted, row_id)
            if after is not None and key >= (after.submitted_at, after.row_id):
                continue
            name = _SERVICES[service][1 if ctx.language == "sw" else 0]
            rows.append(Application(reference, name, status, submitted, position))
        rows.sort(
            key=lambda a: (a.position.submitted_at, a.position.row_id), reverse=True
        )
        return rows[:limit]

    def ping(self) -> bool:
        return True


@lru_cache(maxsize=1)
def get_repository() -> ApplicationRepository:
    if settings.SERVICE_CONFIG.data_driver == "sql":
        return SqlApplicationRepository()
    return InMemoryApplicationRepository()
