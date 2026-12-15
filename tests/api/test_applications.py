"""
Module name   : tests.api.test_applications
Purpose       : API tests for GET /api/v1/applications (IT-010..IT-020, IT-129).
Description   : Through DRF's APIClient against the real URL configuration, middleware,
                authentication, permissions, throttles and the memory driver (3D §5.3.6):
                shape and order, request ID echo, Kiswahili, cursor paging, own rows only,
                validation of every query parameter, rate-limit headers and the 429 path.
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 API-02      Requirements : REQ-TBD
Unit tests    : (this file)
Hard-coding approval : none
Sample execute: .venv/bin/pytest tests/api/test_applications.py

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
2026-12-13 | R23    | CR-0001   | Fix      | IT-015 no longer fails when the random request ID contains "abc"
2026-12-13 | R25    | CR-0001   | CI run   | IT-129 empty query values are 422 (Schemathesis ST201)
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from rest_framework.test import APIClient

from tests.support.tokens import bearer, token

URL = "/api/v1/applications"
RID = "6f1c9a52-3b0e-4b8e-9a63-2d1f0c7e4b11"


def _get(
    api: APIClient, path: str = URL, subject: str = "citizen-demo-001", **headers: Any
) -> Any:
    return api.get(path, **bearer(token(subject)), **headers)


def test_it010_lists_own_applications_newest_first(api: APIClient) -> None:
    response = _get(api)
    assert response.status_code == 200
    body = response.json()
    assert [a["id"] for a in body["data"]] == [
        "APP-2026-100003",
        "APP-2026-100002",
        "APP-2026-100001",
    ]
    assert set(body) == {"data", "page", "metadata"}
    assert set(body["data"][0]) == {"id", "serviceName", "status", "submittedAt"}
    assert body["data"][0]["submittedAt"] == "2026-05-20T07:45:00.000Z"
    assert body["page"] == {"limit": 20, "nextCursor": None}
    assert body["metadata"]["sourceSystem"] == "mcda-citizen-api"


def test_it011_request_id_is_echoed_in_header_and_metadata(api: APIClient) -> None:
    response = _get(api, HTTP_X_REQUEST_ID=RID)
    assert response["X-Request-ID"] == RID
    assert response.json()["metadata"]["requestId"] == RID


def test_it012_kiswahili_names_with_accept_language(api: APIClient) -> None:
    response = _get(api, HTTP_ACCEPT_LANGUAGE="sw")
    assert response["Content-Language"] == "sw"
    assert {a["serviceName"] for a in response.json()["data"]} == {
        "Kibali cha biashara",
        "Kibali cha ujenzi",
    }
    assert _get(api)["Content-Language"] == "en"


def test_it013_cursor_paging(api: APIClient) -> None:
    first = _get(api, f"{URL}?limit=2").json()
    assert len(first["data"]) == 2
    cursor = first["page"]["nextCursor"]
    assert cursor
    second = _get(api, f"{URL}?limit=2&cursor={cursor}").json()
    assert [a["id"] for a in second["data"]] == ["APP-2026-100001"]
    assert second["page"]["nextCursor"] is None


def test_it014_another_citizen_sees_only_their_own(api: APIClient) -> None:
    assert _get(api, subject="citizen-demo-002").json()["data"] == []
    other = _get(api, subject="citizen-demo-003").json()["data"]
    assert [a["id"] for a in other] == ["APP-2026-100004"]


@pytest.mark.parametrize(
    ("query", "field", "issue"),
    [
        ("limit=101", "limit", "max_value"),
        ("limit=0", "limit", "min_value"),
        ("limit=abc", "limit", "invalid"),
        ("cursor=bad%21", "cursor", "invalid"),
        ("cursor=bm9wZQ", "cursor", "invalid_cursor"),
        ("page=2", "page", "unknown_field"),
        ("limit=1&limit=2", "limit", "repeated"),
    ],
)
def test_it015_invalid_queries_are_422_with_details(
    api: APIClient, query: str, field: str, issue: str
) -> None:
    response = _get(api, f"{URL}?{query}")
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert {"field": field, "issue": issue} in body["details"]
    # The value is never echoed. The random request ID (hex) is removed first: it can contain "abc".
    echoed = response.content.decode().replace(response["X-Request-ID"], "")
    assert "abc" not in echoed


def test_it016_kiswahili_problem_title(api: APIClient) -> None:
    response = _get(api, f"{URL}?limit=101", HTTP_ACCEPT_LANGUAGE="sw")
    assert response.json()["title"] == "Baadhi ya sehemu za ombi si sahihi."


def test_it017_rate_limit_headers_show_the_user_limit(api: APIClient) -> None:
    response = _get(api)
    assert response["X-RateLimit-Limit"] == "100"
    assert response["X-RateLimit-Remaining"] == "99"
    assert 1 <= int(response["X-RateLimit-Reset"]) <= 60


def test_it018_user_limit_gives_429_with_retry_after(
    api: APIClient, with_limits: Callable[..., None]
) -> None:
    with_limits(user_per_min=2)
    assert _get(api).status_code == 200
    assert _get(api).status_code == 200
    response = _get(api)
    assert response.status_code == 429
    assert response.json()["code"] == "RATE_LIMITED"
    assert int(response["Retry-After"]) >= 1


def test_it019_client_limit_applies_across_users(
    api: APIClient, with_limits: Callable[..., None]
) -> None:
    with_limits(client_per_min=1)
    assert _get(api).status_code == 200
    assert _get(api, subject="citizen-demo-002").status_code == 429


def test_it020_default_page_size_comes_from_configuration(
    api: APIClient, with_limits: Callable[..., None]
) -> None:
    with_limits(page_size_default=1)
    body = _get(api).json()
    assert body["page"]["limit"] == 1
    assert len(body["data"]) == 1


@pytest.mark.parametrize("query", ["cursor=", "limit=", "limit=&cursor="])
def test_it129_empty_query_values_are_422_not_ignored(
    api: APIClient, query: str
) -> None:
    response = _get(api, f"{URL}?{query}")
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    names = [name.split("=")[0] for name in query.split("&")]
    assert [{"field": n, "issue": "blank"} for n in names] == body["details"]
