"""
Module name   : applications.tests.test_applications_units
Purpose       : Unit tests for the cursor, the service, the repositories and the view rules
                (UT-140..UT-180).
Description   : No HTTP and no database: the SQL repository is tested with the procedure
                call replaced, so the parameters it binds (session user, correlation ID,
                language, limit + 1, cursor, batch run) are checked exactly (3D §4.4 item 3;
                S3-SEC-06, S3-SEC-11, S3-API-16, S3-SEC-07).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 SVC-01, PRC-001   Requirements : REQ-TBD
Unit tests    : (this file)
Hard-coding approval : none
Sample execute: .venv/bin/pytest src/applications/tests

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

import base64
from datetime import UTC, datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any

import pytest

from applications import repositories
from applications.api.permissions import CanListOwnApplications
from applications.domain import KeysetPosition, SessionContext
from applications.repositories import (
    InMemoryApplicationRepository,
    SqlApplicationRepository,
    get_repository,
)
from applications.services.list_my_applications import list_my_applications
from applications.services.page_cursor import decode_cursor, encode_cursor
from common.auth import Principal
from common.errors import ProblemError

CTX = SessionContext("citizen-demo-001", "corr-1", "en")
MOMENT = datetime(2026, 3, 2, 11, 0, tzinfo=UTC)


def _b64(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")


def test_ut160_cursor_round_trip() -> None:
    position = KeysetPosition(MOMENT, 42)
    assert decode_cursor(encode_cursor(position)) == position


@pytest.mark.parametrize(
    "cursor",
    [
        "",
        "x" * 201,
        "bad+chars",
        _b64("v2|2026-03-02T11:00:00.000Z|42"),
        _b64("v1|2026-13-40T11:00:00.000Z|42"),
        _b64("v1|2026-03-02T11:00:00.000Z|0"),
        _b64("v1|2026-03-02T11:00:00Z|42"),
        "A",
        "_w",  # decodes to the byte 0xFF: not UTF-8
    ],
)
def test_ut161_bad_cursors_are_validation_errors(cursor: str) -> None:
    with pytest.raises(ProblemError) as caught:
        decode_cursor(cursor)
    assert caught.value.code == "VALIDATION_ERROR"
    assert caught.value.details[0].field == "cursor"


def test_ut162_cursor_is_utc_whatever_the_offset() -> None:
    nairobi = MOMENT.astimezone(timezone(timedelta(hours=3)))
    assert (
        decode_cursor(encode_cursor(KeysetPosition(nairobi, 1))).submitted_at == MOMENT
    )


def test_ut150_service_pages_with_look_ahead() -> None:
    repo = InMemoryApplicationRepository()
    first = list_my_applications(repo, CTX, limit=2, cursor=None, max_limit=100)
    assert [a.reference for a in first.items] == ["APP-2026-100003", "APP-2026-100002"]
    assert first.next_cursor is not None
    second = list_my_applications(
        repo, CTX, limit=2, cursor=first.next_cursor, max_limit=100
    )
    assert [a.reference for a in second.items] == ["APP-2026-100001"]
    assert second.next_cursor is None


@pytest.mark.parametrize("limit", [0, 101])
def test_ut151_service_refuses_limits_out_of_range(limit: int) -> None:
    with pytest.raises(ProblemError):
        list_my_applications(
            InMemoryApplicationRepository(),
            CTX,
            limit=limit,
            cursor=None,
            max_limit=100,
        )


def test_ut152_memory_driver_returns_only_own_rows_in_language() -> None:
    repo = InMemoryApplicationRepository()
    sw = repo.list_by_applicant(SessionContext("citizen-demo-003", "c", "sw"), 10, None)
    assert [(a.reference, a.service_name) for a in sw] == [
        ("APP-2026-100004", "Kibali cha ujenzi")
    ]
    assert repo.list_by_applicant(SessionContext("nobody", "c", "en"), 10, None) == []
    assert repo.ping()


def test_ut140_sql_repository_binds_session_information(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[list[Any]] = []

    def fake(params: list[Any]) -> list[dict[str, Any]]:
        calls.append(params)
        return [
            {
                "application_id": 7,
                "reference": "APP-2026-000007",
                "service_name": "X",
                "status": "received",
                "submitted_at": MOMENT,
            }
        ]

    monkeypatch.setattr(
        repositories, "LIST_BY_APPLICANT", SimpleNamespace(fetch_all=fake)
    )
    ctx = SessionContext("citizen-demo-001", "corr-9", "sw", batch_run_id="b-1")
    rows = SqlApplicationRepository().list_by_applicant(
        ctx, 21, KeysetPosition(MOMENT, 9)
    )
    assert calls == [["citizen-demo-001", "corr-9", "sw", 21, MOMENT, 9, "b-1"]]
    assert rows[0].reference == "APP-2026-000007"
    assert rows[0].position == KeysetPosition(MOMENT, 7)
    SqlApplicationRepository().list_by_applicant(CTX, 5, None)
    assert calls[1][4:] == [None, None, None]


def test_ut141_sql_repository_ping(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        repositories,
        "HEALTH_PING",
        SimpleNamespace(fetch_all=lambda params: [{"ok": True}]),
    )
    assert SqlApplicationRepository().ping()
    monkeypatch.setattr(
        repositories, "HEALTH_PING", SimpleNamespace(fetch_all=lambda params: [])
    )
    assert not SqlApplicationRepository().ping()


def test_ut142_repository_procedures_are_declared_safely() -> None:
    assert repositories.LIST_BY_APPLICANT.sql.startswith(
        "SELECT application_id, reference, service_name, status, submitted_at "
        "FROM core.usp_application_list_by_applicant(%s, %s, %s, %s, %s, %s, %s)"
    )


def test_ut143_driver_choice_follows_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    from django.conf import settings

    assert isinstance(get_repository(), InMemoryApplicationRepository)
    get_repository.cache_clear()
    monkeypatch.setattr(settings, "SERVICE_CONFIG", SimpleNamespace(data_driver="sql"))
    assert isinstance(get_repository(), SqlApplicationRepository)


def test_ut180_can_list_own_applications() -> None:
    rule = CanListOwnApplications()
    ok = SimpleNamespace(user=Principal("citizen-demo-001", None, frozenset()))
    assert rule.has_permission(ok, None)  # type: ignore[arg-type]
    assert not rule.has_permission(SimpleNamespace(user=None), None)  # type: ignore[arg-type]
    blank = SimpleNamespace(user=Principal("", None, frozenset()))
    assert not rule.has_permission(blank, None)  # type: ignore[arg-type]
