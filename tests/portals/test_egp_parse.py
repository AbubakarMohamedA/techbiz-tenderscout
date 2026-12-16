"""Reading e-GP's recorded answers (§4.2.1-4.2.3): the Active list and the tender notice."""

from __future__ import annotations

import json
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from tenderscout.portals.base import PortalStop
from tenderscout.portals.egp.parse import (
    parse_list,
    parse_notice,
    parse_shown,
)
from tests.portals.egp_site import CATERING, FIXTURES, NOTICES, WORKS, load, notice

pytestmark = pytest.mark.fr("FR-011")

NAIROBI = ZoneInfo("Africa/Nairobi")


def at(day: int, hour: int, minute: int = 0, month: int = 12) -> datetime:
    return datetime(2026, month, day, hour, minute, tzinfo=NAIROBI)


# --- the list -----------------------------------------------------------------------------------
def test_a_recorded_list_answer_parses_into_stubs() -> None:
    page = parse_list(load("active-page-1.json"))

    assert (page.total, len(page.stubs), page.drift) == (977, 10, ())
    stub = page.stubs[0]
    assert (stub.portal, stub.portal_key) == ("EGP", "41495")
    assert stub.tender_ref == "NIRA/913/0463/2026-27"
    assert stub.pe_name == "NATIONAL IRRIGATION AUTHORITY"
    assert stub.title.startswith("CONSTRUCTION WORKS FOR LAST MILE CONNECTIVITY")
    assert (stub.category, stub.method) == ("Works", "Open Tender")
    assert stub.opens_at == at(15, 20, 10)
    assert stub.close_at == at(28, 12)
    assert stub.published_at is None  # the list does not say
    assert stub.terminated is False


def test_day_and_month_are_not_swapped_and_the_time_is_nairobis() -> None:
    (stub,) = [
        s
        for s in parse_list(load("active-page-1.json")).stubs
        if s.portal_key == "41362"
    ]
    assert stub.close_at is not None
    assert stub.close_at.isoformat() == "2027-01-04T09:00:00+03:00"


def test_every_recorded_row_of_both_pages_parses() -> None:
    pages = [parse_list(load(f"active-page-{n}.json")) for n in (1, 2)]
    stubs = [s for p in pages for s in p.stubs]
    assert len({s.portal_key for s in stubs}) == 20
    assert all(s.tender_ref and s.category and s.method for s in stubs)
    assert all(s.opens_at and s.close_at and s.opens_at < s.close_at for s in stubs)
    assert all(s.title == s.title.strip() for s in stubs)


def test_a_row_without_an_end_date_is_kept() -> None:
    body = load("active-page-1.json")
    body["respData"]["tenderDetails"][0]["bidsubmissionenddate"] = None
    body["respData"]["tenderDetails"][1]["bidsubmissionenddate"] = ""
    page = parse_list(body)
    assert len(page.stubs) == 10
    assert [s.close_at for s in page.stubs[:2]] == [None, None]


def test_a_row_that_cannot_be_read_is_named_and_the_others_are_kept() -> None:
    body = load("active-page-1.json")
    body["respData"]["tenderDetails"][3]["bidsubmissionenddate"] = "2026-12-28 12:00"
    del body["respData"]["tenderDetails"][5]["tendertitle"]
    page = parse_list(body)
    assert len(page.stubs) == 8
    assert [d.split(":")[0] for d in page.drift] == [
        "tenderDetails[3].bidsubmissionenddate",
        "tenderDetails[5].tendertitle",
    ]
    assert "2026-12-28" not in " ".join(page.drift)


def test_an_unknown_list_shape_is_a_stop_condition() -> None:
    renamed = load("active-page-1.json")
    for row in renamed["respData"]["tenderDetails"]:
        row["id"] = row.pop("tenderdetailid")
    bodies: tuple[object, ...] = (
        [],
        {"status": 0},
        {"respData": {"rows": []}},
        renamed,
    )
    for body in bodies:
        with pytest.raises(PortalStop, match="RESPONSE_SHAPE: /api/xcommon"):
            parse_list(body)


# --- the notice ---------------------------------------------------------------------------------
def test_a_notice_parses_every_field_of_the_blueprint() -> None:
    found, drift, _ = parse_notice(notice(WORKS))

    assert drift == ()
    assert found.title.startswith("CONSTRUCTION WORKS FOR LAST MILE CONNECTIVITY")
    assert found.tender_ref == "NIRA/913/0463/2026-27"
    assert found.pe_name == "NATIONAL IRRIGATION AUTHORITY"
    assert found.pe_address == "UNYUNYUZI HOUSE, LENANA RD, NORTH"
    assert (found.category, found.category_id) == ("Works", 2)
    assert found.method == "Open Tender"
    assert found.source_of_fund == "GoK"
    assert found.opening_level == "Single"
    assert found.reservation is True
    assert found.reservation_group == "AGPO"
    assert found.reservation_categories == ["Youth"]
    assert (found.pre_bid_meeting, found.pre_bid_at) == (False, None)
    assert found.site_visit is False
    assert found.bid_validity_days == 175
    assert found.bidding_type == "National Bidding"
    assert found.technical_evaluation == "Yes/ No Basis"
    assert found.preference is False
    assert found.joint_venture is False
    assert found.sub_contracting is False
    assert found.bid_evaluation == "Grand total wise"
    assert (found.tender_security, found.tender_security_amount) == (False, None)
    assert found.performance_security is True
    assert found.performance_security_percent == 1
    # Key dates
    assert found.advertised_at == at(15, 20)
    assert found.clarification_until == at(22, 15, 30)
    assert found.submission_from == at(15, 20, 10)
    assert found.closing_at == at(28, 12)
    assert found.opening_at == at(28, 12, 10)


@pytest.mark.parametrize(
    ("tender_id", "category", "method", "dates"),
    [
        (41495, "Works", "Open Tender", (at(22, 15, 30), at(28, 12), at(28, 12, 10))),
        (CATERING, "Non Consultancy Services", "Request for Quotation",
         (at(15, 11), at(18, 10), at(18, 10, 1))),
        (41449, "Non Consultancy Services", "Request for Quotation",
         (at(15, 18, 1), at(16, 9), at(16, 9, 1))),
        (41447, "Goods", "Request for Quotation", (at(15, 11), at(18, 11), at(18, 11, 5))),
        (41410, "Non Consultancy Services", "Request for Quotation",
         (at(16, 0), at(17, 10), at(17, 10, 1))),
    ],
)  # fmt: skip
def test_all_recorded_notices_give_what_their_pages_show(
    tender_id: int,
    category: str,
    method: str,
    dates: tuple[datetime, datetime, datetime],
) -> None:
    """The expected values were read from the recorded pages' text, not from the JSON."""
    found, drift, _ = parse_notice(notice(tender_id))
    assert drift == ()
    assert (found.category, found.method) == (category, method)
    assert (found.clarification_until, found.closing_at, found.opening_at) == dates


@pytest.mark.parametrize("value", [None, "", "-"])
def test_a_notice_may_say_nothing_about_a_date(value: str | None) -> None:
    body = notice(WORKS)
    body["respData"]["bidSubmissionEndDateTime"] = value
    found, drift, _ = parse_notice(body)
    assert (found.closing_at, drift) == (None, ())


def test_a_date_that_cannot_be_read_is_named_and_the_notice_is_kept() -> None:
    body = notice(WORKS)
    body["respData"]["bidSubmissionEndDateTime"] = "28th December, noon"
    del body["respData"]["bidOpeningDateTime"]
    found, drift, _ = parse_notice(body)
    assert (found.closing_at, found.opening_at) == (None, None)
    assert found.clarification_until == at(22, 15, 30)
    assert drift == (
        "notice.bidSubmissionEndDateTime: not a date",
        "notice.bidOpeningDateTime: missing",
    )


def test_an_unknown_notice_shape_is_a_stop_condition() -> None:
    bodies: tuple[object, ...] = ([], {"respData": None}, {"respData": {"x": 1}})
    for body in bodies:
        with pytest.raises(PortalStop, match="RESPONSE_SHAPE: /api/tender"):
            parse_notice(body)


def test_the_labels_of_the_page_are_the_backup_for_the_json() -> None:
    shown = {
        "Tender Title": "Supply of software",
        "Procuring Entity": "Example Authority",
        "Procurement Category": "Goods",
        "Procurement Method": "Open Tender",
        "Is Reservation Applicable?": "Yes",
        "Pre-Bid Meeting": "Not Applicable",
        "Bid Validity Period (In Days)": "175",
        "Pre-Bid Clarification End Date & Time": "22/12/2026 15:30",
        "Tender Submission End Date & Time": "28/12/2026 12:00",
        "Tender Opening Date & Time": "28/12/2026 12:10",
        "A new field": "ignored",
    }
    found, drift, _ = parse_shown(shown)
    assert drift == ()
    assert (found.title, found.pe_name) == ("Supply of software", "Example Authority")
    assert (found.category, found.method) == ("Goods", "Open Tender")
    assert (found.reservation, found.pre_bid_meeting) == (True, False)
    assert found.bid_validity_days == 175
    assert found.clarification_until == at(22, 15, 30)
    assert (found.closing_at, found.opening_at) == (at(28, 12), at(28, 12, 10))


def test_the_fixtures_name_no_person() -> None:
    # Two list pages and the category lookup (FR-013), besides the notices.
    recordings = [
        p for p in FIXTURES.glob("*.json") if p.name != "packs.json"
    ]  # FR-071
    assert len(recordings) == len(NOTICES) + 3
    for path in FIXTURES.glob("*.json"):
        text = json.dumps(json.loads(path.read_text(encoding="utf-8")))
        assert "contactPerson" not in text
        assert "HOPList" not in text
        assert "@" not in text
