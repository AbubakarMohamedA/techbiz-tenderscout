"""The category gate in the nightly run of both portals: real Chromium, pages from 127.0.0.1. What is
kept is recorded. The choice of tenders to download is switched off here, so that only the gate is
tested; `test_choice_runs.py` tests both together."""

from __future__ import annotations

import copy
from collections.abc import Callable
from datetime import datetime
from typing import Any
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

import pytest

from common.storage import ObjectStore
from tenderscout.db.models import (
    AuditLog,
    CrawlRun,
    Document,
    Notification,
    Tender,
    TenderSource,
)
from tenderscout.portals.egp import adapter as egp_adapter
from tenderscout.portals.ppip import adapter as ppip_adapter
from tenderscout.portals.ppip.adapter import ACTIVE_TENDERS, last_success
from tenderscout.portals.wanted import nothing_yet
from tenderscout.scheduling.runs import RunMode, portal_run
from tests.portals.conftest import Clock, Crawler
from tests.portals.egp_site import PACK, TYPES, EgpSite, notice
from tests.portals.ppip_data import PAGE_1, PAGE_2, load, page_of, tender
from tests.portals.site import Answer, Site, as_json, html

pytestmark = pytest.mark.fr("FR-013")
visible = pytest.mark.usefixtures("virtual_display")
NAIROBI = ZoneInfo("Africa/Nairobi")
Night = Callable[[], CrawlRun]


@pytest.fixture
def store(crawler: Crawler) -> ObjectStore:
    return crawler.store


def gate_only(store: ObjectStore, clock: Clock) -> dict[str, Any]:
    """Nothing is chosen for download: only the gate is tested here."""
    return {"wanted": nothing_yet, "store": store, "sleep": clock.sleep}


@pytest.fixture
def ppip_night(site: Site, store: ObjectStore, clock: Clock) -> Night:
    site.serve("/tenders", html("<div id=app></div>"))

    def night() -> CrawlRun:
        with portal_run("PPIP", RunMode.MAIN) as run:
            ppip_adapter.read_active(run, base_url=site.url, **gate_only(store, clock))
        return CrawlRun.objects.get(pk=run.row.pk)

    return night


@pytest.fixture
def egp_night(egp: EgpSite, store: ObjectStore, clock: Clock) -> Night:
    def night() -> CrawlRun:
        with portal_run("EGP", RunMode.MAIN) as run:
            egp_adapter.read_active(
                run, base_url=egp.site.url, **gate_only(store, clock)
            )
        return CrawlRun.objects.get(pk=run.row.pk)

    return night


def titles() -> set[str]:
    return set(Tender.objects.values_list("title", flat=True))


def drops() -> dict[str, str]:
    rows = AuditLog.objects.filter(action="DECISION", entity="listed_tender")
    return {r.entity_id: r.details["reason"] for r in rows}


# --- PPIP ---------------------------------------------------------------------------------------
def ppip_tender(number: int, category_id: int, title: str) -> dict[str, Any]:
    record = tender()
    record.update(id=number, ocid=f"ocds-{number}", title=title)
    record["procurement_category"] = {"id": category_id, "title": "as the portal says"}
    return record


def asked_pages(site: Site) -> list[str]:
    asked = [r for r in site.requests if r.startswith(ACTIVE_TENDERS)]
    return [parse_qs(urlsplit(r).query)["page"][0] for r in asked]


def test_a_ppip_night_records_what_the_gate_keeps_and_downloads_nothing(
    ppip_night: Night, site: Site
) -> None:
    records = [
        ppip_tender(1, 4, "Cleaning services"),  # a service: for the classifier
        ppip_tender(2, 1, "Supply of a revenue collection system"),
        ppip_tender(3, 1, "Supply of pipes"),  # unclear
        ppip_tender(4, 1, "Supply of furniture"),
        ppip_tender(5, 2, "Construction of a digital hub"),
        ppip_tender(6, 2, "Registration of contractors"),
        ppip_tender(7, 1, "Pre-qualification of suppliers of stationery"),
    ]
    site.serve(ACTIVE_TENDERS, as_json(page_of(records)))

    row = ppip_night()

    assert (row.status, row.tenders_seen, row.tenders_new) == ("SUCCEEDED", 7, 5)
    kept = set(TenderSource.objects.values_list("portal_key", flat=True))
    assert kept == {"ocds-1", "ocds-2", "ocds-3", "ocds-6", "ocds-7"}
    assert set(drops()) == {"PPIP:ocds-4", "PPIP:ocds-5"}
    calls = Tender.objects.filter(is_registration_call=True)
    assert {t.title for t in calls} == {records[5]["title"], records[6]["title"]}
    assert Document.objects.count() == row.docs_downloaded == 0
    assert not [p for p in site.hits if p.startswith("/storage/")]


def test_the_category_is_the_portals_not_the_document_templates(
    ppip_night: Night, site: Site
) -> None:
    """Nine of the 21 sample tenders use goods-type documents, yet none is Goods there."""
    record = ppip_tender(1, 3, "Provision of support")
    record["procurement_category"]["title"] = "Non Consultancy Services"
    for document in record["documents"]:
        document["description"] = "Standard Tender Document for Procurement of Goods"
    site.serve(ACTIVE_TENDERS, as_json(page_of([record])))

    ppip_night()

    assert Tender.objects.get().category == "Non Consultancy Services"
    assert drops() == {}


# --- the first run that records (ADR 0031) ------------------------------------------------------
def earlier_run(day: int, new: int | None, status: str = "SUCCEEDED") -> None:
    CrawlRun.objects.create(
        portal="PPIP",
        mode="MAIN",
        status=status,
        started_at=datetime(2026, 12, day, 0, 0, tzinfo=NAIROBI),
        tenders_seen=50,
        tenders_new=new,
    )


def test_the_first_run_that_records_tenders_reads_every_page(
    ppip_night: Night, site: Site
) -> None:
    """Earlier nights only read the list: what they saw was never recorded."""
    earlier_run(27, 0)
    earlier_run(28, 0)
    pages = [load(PAGE_1), load(PAGE_2), load(PAGE_2)]
    for record in pages[2]["data"]:
        record.update(ocid=f"old-{record['ocid']}", published_at="2026-11-01 00:00:00")
    for number, page in enumerate(pages, 1):
        page.update(current_page=number, last_page=3)
    site.serve(ACTIVE_TENDERS, *map(as_json, pages))

    row = ppip_night()

    assert asked_pages(site) == ["1", "2", "3"]
    assert row.tenders_seen == 150
    assert TenderSource.objects.filter(portal_key__startswith="old-").exists()
    assert (row.tenders_new or 0) > 0

    # From then on a night reads back to the last one, as before.
    CrawlRun.objects.filter(pk=row.pk).update(
        started_at=datetime(2026, 12, 18, 1, 0, tzinfo=NAIROBI)
    )
    site.requests.clear()
    site.serve(ACTIVE_TENDERS, *map(as_json, pages))
    ppip_night()
    assert asked_pages(site) == ["1", "2"]


@pytest.mark.django_db
def test_a_first_recording_run_that_failed_does_not_count() -> None:
    earlier_run(10, 0)
    earlier_run(11, None)
    earlier_run(12, 30, "FAILED")
    earlier_run(13, 30, "HALTED")
    assert last_success("PPIP") is None
    earlier_run(14, 5)
    earlier_run(15, 0)  # nothing new that night: reading back a little further is safe
    assert last_success("PPIP") == datetime(2026, 12, 14, 0, 0, tzinfo=NAIROBI)


# --- e-GP ---------------------------------------------------------------------------------------
def egp_rows(egp: EgpSite, *tenders: tuple[int, str, str]) -> None:
    template = egp.rows[0]
    egp.rows = [
        copy.deepcopy(template)
        | {
            "tenderdetailid": tender_id,
            "tenderrefno": f"X/{tender_id}",
            "procurementCategory": category,
            "tendertitle": title,
        }
        for tender_id, category, title in tenders
    ]


def egp_notice(egp: EgpSite, tender_id: int, title: str, brief: str) -> None:
    body = notice(41447)  # a recorded Goods notice
    body["respData"].update(
        tenderTitle=title, reqBrief=brief, tenderRefNo=f"X/{tender_id}"
    )
    egp.notices[tender_id] = body


SERVICES = "Non Consultancy Services"


@visible
def test_an_egp_night_reads_the_notices_of_unclear_goods_only(
    egp_night: Night, egp: EgpSite
) -> None:
    egp_rows(
        egp,
        (1, SERVICES, "CATERING"),
        (2, "Works", "CONSTRUCTION OF A WALL"),
        (3, "Works", "REGISTRATION OF CONTRACTORS"),
        (4, "Goods", "SUPPLY OF FURNITURE"),
        (5, "Goods", "SUPPLY OF ASSET MANAGEMENT SOFTWARE"),
        (6, "Goods", "LOT 1"),
        (7, "Goods", "LOT 2"),
        (8, "Goods", "LOT 3"),
        (9, "Goods", "REGISTRATION OF SUPPLIERS OF STATIONERY"),
    )
    egp_notice(egp, 6, "LOT 1", "AN ERP FOR THE COUNTY")
    egp_notice(egp, 7, "LOT 2", "OFFICE STATIONERY")
    egp_notice(egp, 8, "LOT 3", "AS PER THE ATTACHED LIST")

    row = egp_night()

    assert (row.status, row.tenders_seen, row.tenders_new) == ("SUCCEEDED", 9, 6)
    kept = set(TenderSource.objects.values_list("portal_key", flat=True))
    assert kept == {"1", "3", "5", "6", "8", "9"}
    assert [egp.opened(i) for i in range(1, 10)] == [0, 0, 0, 0, 0, 1, 1, 1, 0]
    reasons = drops()
    assert set(reasons) == {"EGP:2", "EGP:4", "EGP:7"}
    assert "stationery" in reasons["EGP:7"]
    # Nothing was downloaded, also not to decide.
    assert not [hit for hit in egp.site.hits if hit.startswith(PACK)]
    assert Document.objects.count() == 0
    # The notice that was read is kept for the classifier.
    source = TenderSource.objects.get(portal_key="6")
    assert source.raw_json["notice"]["reqBrief"] == "AN ERP FOR THE COUNTY"
    assert source.tender.published_at is not None

    # The next night opens no notice again, and logs no drop twice.
    logged = AuditLog.objects.filter(action="DECISION").count()
    second = egp_night()
    assert (second.status, second.tenders_new) == ("SUCCEEDED", 0)
    assert [egp.opened(i) for i in (6, 7, 8)] == [1, 1, 1]
    assert AuditLog.objects.filter(action="DECISION").count() == logged
    source.refresh_from_db()
    assert "notice" in source.raw_json


@visible
def test_an_unclear_tender_whose_notice_does_not_open_is_kept(
    egp_night: Night, egp: EgpSite
) -> None:
    egp_rows(egp, (6, "Goods", "LOT 1"), (1, SERVICES, "CATERING"))
    egp.notice_answers = [Answer(b"", 500)] * 4

    row = egp_night()

    assert row.status == "SUCCEEDED"
    assert titles() == {"LOT 1", "CATERING"}


@visible
def test_egp_categories_come_from_the_lookup_the_page_loads(
    egp_night: Night, egp: EgpSite
) -> None:
    """The portal renames Works to what we call Goods: the ID still says Works."""
    types = [
        {"procurementTypeId": 2, "procurementType": "Goods"},
        {"procurementTypeId": 4, "procurementType": "Works"},
    ]
    egp.site.serve(TYPES, as_json(types))
    egp_rows(egp, (1, "Works", "LOT 1"), (2, "Goods", "SOFTWARE"))

    egp_night()

    assert titles() == {"LOT 1"}
    assert drops() == {"EGP:2": "Works"}


@visible
def test_without_the_lookup_egp_is_halted_and_nothing_is_dropped(
    egp_night: Night, egp: EgpSite
) -> None:
    egp.site.serve(TYPES, as_json({"respData": []}))
    row = egp_night()
    assert row.status == "HALTED"
    assert "get-master-procurementtype" in (row.notes or "")
    assert Notification.objects.filter(template="portal_halted").exists()
    assert drops() == {}


@visible
def test_a_lookup_that_fails_once_is_tried_again(
    egp_night: Night, egp: EgpSite
) -> None:
    good = [{"procurementTypeId": 4, "procurementType": SERVICES}]
    egp.site.serve(TYPES, Answer(b"", 503), as_json(good))
    egp_rows(egp, (1, SERVICES, "CATERING"))
    row = egp_night()
    assert (row.status, row.errors, row.tenders_new) == ("SUCCEEDED", 1, 1)
