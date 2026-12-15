"""
Module name   : tests.integration.test_sql_repository
Purpose       : The repository and the API against PostgreSQL as the service login (IT-120..IT-126).
Description   : Runs only under tools/test-int.sh, which builds a throwaway database from the
                real migrations and seed and connects as the EXECUTE-only login. Proves the
                procedure call works end to end (own rows, language, keyset paging, readiness),
                that the login cannot read tables directly (S3-SEC-23), and that invalid input
                rejected by the procedure is not mistaken for an outage (3D §4.11; S3-SEC-06).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 PRC-001, PRC-020   Requirements : REQ-TBD
Unit tests    : (this file)
Hard-coding approval : none
Sample execute: tools/test-int.sh

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

import pytest
from django.db import DatabaseError, connection
from rest_framework.test import APIClient

from applications.domain import SessionContext
from applications.repositories import LIST_BY_APPLICANT, SqlApplicationRepository
from applications.services.list_my_applications import list_my_applications
from common.db import sql_state
from tests.support.tokens import bearer, token

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
CTX = SessionContext("citizen-demo-001", "it-corr-120", "en")


def test_it120_own_rows_newest_first() -> None:
    rows = SqlApplicationRepository().list_by_applicant(CTX, 10, None)
    assert [r.reference for r in rows] == [
        "APP-2026-100003",
        "APP-2026-100002",
        "APP-2026-100001",
    ]
    other = SessionContext("citizen-demo-002", "it-corr-120b", "en")
    assert SqlApplicationRepository().list_by_applicant(other, 10, None) == []


def test_it121_kiswahili_service_names() -> None:
    ctx = SessionContext("citizen-demo-003", "it-corr-121", "sw")
    rows = SqlApplicationRepository().list_by_applicant(ctx, 10, None)
    assert [(r.service_name, r.status) for r in rows] == [
        ("Kibali cha ujenzi", "rejected")
    ]


def test_it122_keyset_paging_through_the_service() -> None:
    repo = SqlApplicationRepository()
    first = list_my_applications(repo, CTX, limit=2, cursor=None, max_limit=100)
    second = list_my_applications(
        repo, CTX, limit=2, cursor=first.next_cursor, max_limit=100
    )
    assert [a.reference for a in second.items] == ["APP-2026-100001"]
    assert second.next_cursor is None


def test_it123_service_login_cannot_read_tables() -> None:
    with pytest.raises(DatabaseError) as caught, connection.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM core.application")
    assert sql_state(caught.value) == "42501"


def test_it124_readiness_ping() -> None:
    assert SqlApplicationRepository().ping()


def test_it125_api_end_to_end_on_the_procedure(api: APIClient) -> None:
    response = api.get(
        "/api/v1/applications?limit=2",
        HTTP_ACCEPT_LANGUAGE="sw",
        **bearer(token()),
    )
    assert response.status_code == 200
    body = response.json()
    assert [a["id"] for a in body["data"]] == ["APP-2026-100003", "APP-2026-100002"]
    assert body["data"][0]["serviceName"] == "Kibali cha biashara"
    assert api.get("/health/ready").status_code == 200


def test_it126_invalid_input_is_an_error_not_an_outage() -> None:
    with pytest.raises(DatabaseError) as caught:
        LIST_BY_APPLICANT.fetch_all(
            ["citizen-demo-001", "c", "fr", 5, None, None, None]
        )
    assert sql_state(caught.value) == "22023"
