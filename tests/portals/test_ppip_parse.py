"""PPIP's active-tenders answer becomes TenderStubs (§4.1.2, §6.2.2); a changed shape is caught."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from tenderscout.portals.base import PortalStop, StopReason
from tenderscout.portals.ppip.parse import parse_active_page
from tenderscout.portals.ppip.privacy import PRIVATE_KEYS
from tests.portals.ppip_data import (
    IPPMS_DOCS,
    IPPMS_OCID,
    PAGE_1,
    PAGE_2,
    SYSTEM,
    load,
    page_of,
    tender,
)

pytestmark = pytest.mark.fr("FR-009")

NAIROBI = ZoneInfo("Africa/Nairobi")


def test_a_recorded_page_becomes_stubs_with_close_at_in_nairobi_time() -> None:
    page = parse_active_page(load(SYSTEM))

    assert (page.number, page.last, page.drift) == (1, 2, ())
    assert len(page.stubs) == 10
    stub = page.stubs[0]
    assert (stub.portal, stub.portal_key) == ("PPIP", IPPMS_OCID)
    assert stub.tender_ref == "ORPP/OT/02/2026-2027"
    assert stub.title.startswith("PROVISION FOR THE UPGRADE AND ENHANCEMENT")
    assert stub.pe_name == "Office of the Registrar of Political Parties"
    assert stub.pe_portal_id == 5254
    assert (stub.category_id, stub.category) == (4, "Consultancy Services")
    assert stub.method == "Open Tender"
    assert stub.terminated is False
    # "2026-12-17 11:00:00" is local time in Nairobi (UTC+3), not UTC.
    assert stub.close_at == datetime(2026, 12, 17, 11, 0, tzinfo=NAIROBI)
    assert stub.close_at.utcoffset() == timedelta(hours=3)
    assert stub.close_at.astimezone(UTC) == datetime(2026, 12, 17, 8, 0, tzinfo=UTC)
    assert stub.published_at == datetime(2026, 12, 3, tzinfo=NAIROBI)
    assert [(d.portal_doc_id, d.url, d.doc_type) for d in stub.documents] == [
        ("1631168", IPPMS_DOCS["1631168"], "NOTICE"),
        ("1631198", IPPMS_DOCS["1631198"], "TENDER_DOCUMENT"),
    ]
    assert stub.documents[0].title == "1796283208087-TENDER NOTICE"


@pytest.mark.parametrize(("name", "count"), [(PAGE_1, 50), (PAGE_2, 50), (SYSTEM, 10)])
def test_every_recorded_tender_is_read(name: str, count: int) -> None:
    body = load(name)
    page = parse_active_page(body)
    assert page.drift == ()
    assert len(page.stubs) == count
    for stub, record in zip(page.stubs, body["data"], strict=True):
        assert stub.close_at is not None
        assert stub.close_at.tzinfo == NAIROBI
        assert stub.close_at.strftime("%Y-%m-%d %H:%M:%S") == record["close_at"]
        assert len(stub.documents) == len(record["documents"])


def test_the_title_filter_page_lists_24_documents() -> None:
    page = parse_active_page(load(SYSTEM))
    assert sum(len(s.documents) for s in page.stubs) == 24


def test_document_types_are_named_as_the_document_table_names_them() -> None:
    kinds = {
        d.doc_type
        for name in (PAGE_1, PAGE_2, SYSTEM)
        for s in parse_active_page(load(name)).stubs
        for d in s.documents
    }
    assert kinds == {"NOTICE", "TENDER_DOCUMENT", "OTHER"}


def test_a_terminated_tender_says_so() -> None:
    record = tender() | {"terminated": 1}
    (stub,) = parse_active_page(page_of([record])).stubs
    assert stub.terminated is True


def _keys(value: Any) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in _keys(v)}
    if isinstance(value, list):
        return {k for v in value for k in _keys(v)}
    return set()


def test_the_kept_record_holds_no_personal_data() -> None:
    record = tender()
    person = {
        "name": "A. Officer",
        "email": "officer@example.org",
        "phone": "+254700000000",
    }
    record["created_by"] = person
    record["pe"]["email"] = "entity@example.org"
    record["bidders"] = [{"name": "Some Supplier Ltd"}]
    record["documents"][0]["created_by"] = 1
    (stub,) = parse_active_page(page_of([record])).stubs
    assert not _keys(stub.raw) & PRIVATE_KEYS
    assert "officer@example.org" not in str(stub.raw)
    assert stub.raw["ocid"] == IPPMS_OCID


# --- the shape changed --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "body",
    [
        {"items": []},
        [],
        "<html>",
        {"current_page": 1, "last_page": 1, "per_page": 50, "total": 1, "data": "x"},
        {"current_page": "one", "last_page": 1, "per_page": 50, "total": 0, "data": []},
    ],
)
def test_an_unexpected_page_shape_is_a_stop_condition(body: object) -> None:
    with pytest.raises(PortalStop) as stop:
        parse_active_page(body)
    assert stop.value.reason is StopReason.RESPONSE_SHAPE
    assert "/api/active-tenders" in str(stop.value)


def test_a_page_where_no_tender_can_be_read_is_a_stop_condition() -> None:
    broken = [
        {k: v for k, v in tender(SYSTEM, i).items() if k != "ocid"} for i in range(3)
    ]
    with pytest.raises(PortalStop) as stop:
        parse_active_page(page_of(broken))
    assert stop.value.reason is StopReason.RESPONSE_SHAPE
    assert "data[0].ocid: missing" in str(stop.value)


@pytest.mark.parametrize(
    ("change", "where"),
    [
        ({"close_at": None}, "data[1].close_at"),
        ({"close_at": "2026-12-17T11:00:00Z"}, "data[1].close_at"),
        ({"close_at": "17/12/2026 11:00"}, "data[1].close_at"),
        ({"documents": None}, "data[1].documents"),
        ({"pe": None}, "data[1].pe"),
        ({"title": 5}, "data[1].title"),
    ],
)
def test_one_unreadable_tender_is_left_out_and_named(
    change: dict[str, Any], where: str
) -> None:
    records = [tender(SYSTEM, i) for i in range(3)]
    records[1] |= change
    page = parse_active_page(page_of(records))
    assert [s.portal_key for s in page.stubs] == [
        records[0]["ocid"],
        records[2]["ocid"],
    ]
    assert len(page.drift) == 1
    assert page.drift[0].startswith(f"{where}: ")


def test_drift_names_places_never_page_text() -> None:
    record = tender() | {"close_at": "SECRET VALUE FROM THE PAGE"}
    page = parse_active_page(page_of([record, tender(SYSTEM, 1)]))
    assert "SECRET" not in page.drift[0]
