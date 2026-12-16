"""The PPIP adapter (§6.2.2) end to end: real Chromium, the recorded answers served from 127.0.0.1.

The site stands in for tenders.go.ke: `/tenders` is the app's page, `/api/active-tenders` gives the
recorded pages one after the other, and the documents are served at their recorded paths.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from datetime import datetime
from typing import Any
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

import pytest

from tenderscout.db.models import (
    AuditLog,
    CrawlRun,
    Document,
    Notification,
    Tender,
    TenderSource,
)
from tenderscout.portals.browser import PortalBrowser
from tenderscout.portals.ppip.adapter import (
    ACTIVE_TENDERS,
    PpipAdapter,
    active_work,
    last_success,
)
from tenderscout.portals.types import TenderStub
from tests.portals.conftest import Clock, Crawler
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
from tests.portals.site import Answer, Site, as_json, html

pytestmark = pytest.mark.fr("FR-009")

NAIROBI = ZoneInfo("Africa/Nairobi")
APP = "<div id=app>Tenders</div>"


@pytest.fixture(autouse=True)
def a_little_real_pace(clock: Clock) -> None:
    """Chromium drops the 11th download within a second; the real pace is 3-8 s a page."""
    clock.real_s = 0.12


def everything(_stub: TenderStub) -> bool:
    return True


def pdf(path: str) -> Answer:
    """A stand-in file, different for each path."""
    return Answer(b"%PDF-1.7 " + path.encode(), 200, "application/pdf")


def serve_pages(site: Site, *pages: dict[str, Any]) -> None:
    site.serve("/tenders", html(APP))
    site.serve(ACTIVE_TENDERS, *(as_json(p) for p in pages))


def serve_documents(site: Site, records: list[dict[str, Any]]) -> list[str]:
    paths = [d["url"] for r in records for d in r["documents"]]
    for path in paths:
        site.serve(path, pdf(path))
    return paths


def asked_pages(site: Site) -> list[dict[str, list[str]]]:
    return [
        parse_qs(urlsplit(r).query)
        for r in site.requests
        if r.startswith(ACTIVE_TENDERS)
    ]


def listing(since: datetime | None, seen: list[str]) -> Callable[[PortalBrowser], Any]:
    async def work(browser: PortalBrowser) -> None:
        adapter = PpipAdapter(browser)
        await adapter.open()
        async for stub in adapter.list_tenders("active", since):
            seen.append(stub.portal_key)

    return work


# --- paging -------------------------------------------------------------------------------------
def test_paging_stops_at_the_first_page_older_than_the_last_run_minus_2_days(
    crawler: Crawler, site: Site
) -> None:
    # Last success at 18 Dec 01:00, so the overlap starts 16 Dec 01:00. Page 1 runs from
    # 28 Dec down to 15 Dec; page 2 (15 Dec and older) is older than that from its first row.
    serve_pages(site, load(PAGE_1), load(PAGE_2), load(PAGE_2))
    since = datetime(2026, 12, 18, 1, 0, tzinfo=NAIROBI)
    seen: list[str] = []

    row = crawler(listing(since, seen))

    assert row.status == "SUCCEEDED"
    assert [q["page"] for q in asked_pages(site)] == [["1"], ["2"]]
    assert seen == [t["ocid"] for t in load(PAGE_1)["data"]]
    assert row.tenders_seen == 50


def test_a_page_with_some_newer_tenders_is_read_and_the_next_one_asked_for(
    crawler: Crawler, site: Site
) -> None:
    older = load(PAGE_2)
    older.update(current_page=3)
    for record in older["data"]:
        record["published_at"] = "2026-11-01 00:00:00"
    serve_pages(site, load(PAGE_1), load(PAGE_2), older)
    since = datetime(2026, 12, 16, 12, 0, tzinfo=NAIROBI)  # overlap from 14 Dec 12:00
    seen: list[str] = []

    crawler(listing(since, seen))

    assert [q["page"] for q in asked_pages(site)] == [["1"], ["2"], ["3"]]
    assert len(seen) == 100


def test_without_an_earlier_run_every_page_is_read_up_to_the_last(
    crawler: Crawler, site: Site
) -> None:
    first, second = load(PAGE_1), load(PAGE_2)
    first["last_page"] = second["last_page"] = 2
    serve_pages(site, first, second)
    seen: list[str] = []

    crawler(listing(None, seen))

    assert [q["page"] for q in asked_pages(site)] == [["1"], ["2"]]
    assert len(seen) == 100


def test_pages_are_asked_for_from_inside_the_page_50_at_a_time_newest_first(
    crawler: Crawler, site: Site
) -> None:
    serve_pages(site, page_of([tender()]))
    crawler(listing(None, []))

    (query,) = asked_pages(site)
    assert query == {
        "perpage": ["50"],
        "page": ["1"],
        "sortby": ["published_at"],
        "order": ["desc"],
    }
    # The app's own page was opened first, so the call is the page's, with its cookies.
    assert site.hits[0] == "/tenders"


def test_only_the_active_tab_exists_on_ppip(crawler: Crawler, site: Site) -> None:
    serve_pages(site, page_of([tender()]))

    async def work(browser: PortalBrowser) -> None:
        adapter = PpipAdapter(browser)
        with pytest.raises(ValueError, match="closed"):
            async for _ in adapter.list_tenders("closed", None):
                pass

    assert crawler(work).status == "SUCCEEDED"


# --- documents ----------------------------------------------------------------------------------
def test_all_documents_of_a_fixture_tender_are_downloaded_once(
    crawler: Crawler, site: Site
) -> None:
    record = tender()
    serve_pages(site, page_of([record]))
    paths = serve_documents(site, [record])
    assert sorted(paths) == sorted(IPPMS_DOCS.values())

    first = crawler(active_work(None, everything))
    second = crawler(active_work(None, everything))

    assert [site.count(p) for p in paths] == [1, 1]
    assert (first.status, first.docs_downloaded) == ("SUCCEEDED", 2)
    assert (second.status, second.docs_downloaded) == ("SUCCEEDED", 0)
    source = TenderSource.objects.get(portal="PPIP", portal_key=IPPMS_OCID)
    documents = Document.objects.filter(tender=source.tender)
    assert {d.portal_doc_id: d.source_url for d in documents} == {
        doc_id: f"{site.url}{path}" for doc_id, path in IPPMS_DOCS.items()
    }
    for document in documents:
        path = IPPMS_DOCS[document.portal_doc_id]
        stored = crawler.store.get(document.storage_key)
        assert stored == pdf(path).body
        assert document.sha256 == hashlib.sha256(stored).hexdigest()
    assert {d.doc_type for d in documents} == {"NOTICE", "TENDER_DOCUMENT"}


def test_every_document_of_a_recorded_page_is_downloaded_once(
    crawler: Crawler, site: Site
) -> None:
    records = load(SYSTEM)["data"]
    serve_pages(site, page_of(records))
    paths = serve_documents(site, records)

    row = crawler(active_work(None, everything))

    assert row.docs_downloaded == len(paths) == 24
    assert all(site.count(p) == 1 for p in paths)
    assert Document.objects.count() == 24


def test_only_wanted_tenders_are_recorded_and_their_documents_fetched(
    crawler: Crawler, site: Site
) -> None:
    records = load(SYSTEM)["data"][:3]
    serve_pages(site, page_of(records))
    paths = serve_documents(site, records)

    def only_the_first(stub: TenderStub) -> bool:
        return stub.portal_key == IPPMS_OCID

    row = crawler(active_work(None, only_the_first))

    assert row.tenders_seen == 3
    assert list(TenderSource.objects.values_list("portal_key", flat=True)) == [
        IPPMS_OCID
    ]
    assert [p for p in paths if site.count(p)] == list(IPPMS_DOCS.values())


def test_a_missing_document_is_counted_and_the_others_still_come(
    crawler: Crawler, site: Site
) -> None:
    record = tender()
    serve_pages(site, page_of([record]))
    site.serve(IPPMS_DOCS["1631198"], pdf("x"))  # the notice is not served: 404

    row = crawler(active_work(None, everything))

    assert row.status == "SUCCEEDED"
    assert row.errors == 1
    assert list(Document.objects.values_list("portal_doc_id", flat=True)) == ["1631198"]


def test_a_document_on_another_site_is_not_fetched(
    crawler: Crawler, site: Site
) -> None:
    record = tender()
    record["documents"][0]["url"] = "https://elsewhere.example/storage/x.pdf"
    serve_pages(site, page_of([record]))
    site.serve(IPPMS_DOCS["1631198"], pdf("x"))

    row = crawler(active_work(None, everything))

    assert row.status == "SUCCEEDED"
    assert list(Document.objects.values_list("portal_doc_id", flat=True)) == ["1631198"]


# --- the tender record --------------------------------------------------------------------------
def test_a_wanted_tender_is_recorded_once_by_its_ocid(
    crawler: Crawler, site: Site
) -> None:
    serve_pages(site, page_of([tender()]))
    serve_documents(site, [tender()])

    first = crawler(active_work(None, everything))
    second = crawler(active_work(None, everything))

    assert (first.tenders_new, second.tenders_new) == (1, 0)
    source = TenderSource.objects.get()
    assert (source.portal, source.portal_key) == ("PPIP", IPPMS_OCID)
    assert source.last_seen_at is not None
    assert source.raw_json["id"] == 315889
    assert "created_by" not in source.raw_json
    row = Tender.objects.get()
    assert row.tender_ref == "ORPP/OT/02/2026-2027"
    assert row.closing_at == datetime(2026, 12, 17, 11, 0, tzinfo=NAIROBI)
    assert row.published_at == datetime(2026, 12, 3, tzinfo=NAIROBI)
    assert (row.category, row.method, row.status) == (
        "Consultancy Services",
        "Open Tender",
        "OPEN",
    )
    assert row.pe is not None
    assert row.pe.name == "Office of the Registrar of Political Parties"
    assert row.pe.ppip_pe_id == 5254
    entries = AuditLog.objects.filter(action="CRAWL", entity="tender")
    assert [e.details["new"] for e in entries.order_by("id")] == [True, False]
    assert {e.details["tender_id"] for e in entries} == {row.pk}


def test_a_changed_tender_is_updated_and_a_terminated_one_cancelled(
    crawler: Crawler, site: Site
) -> None:
    changed = tender() | {"close_at": "2026-12-24 10:00:00", "terminated": 1}
    serve_pages(site, page_of([tender()]), page_of([changed]))
    serve_documents(site, [tender()])

    crawler(active_work(None, everything))
    crawler(active_work(None, everything))

    row = Tender.objects.get()
    assert row.closing_at == datetime(2026, 12, 24, 10, 0, tzinfo=NAIROBI)
    assert row.status == "CANCELLED"


# --- the shape changed --------------------------------------------------------------------------
def _alerts(template: str) -> list[tuple[str, str]]:
    rows = Notification.objects.filter(template=template).order_by("id")
    return [(n.channel, n.recipient) for n in rows]


@pytest.mark.parametrize(
    "answer",
    [
        as_json({"items": [], "count": 0}),
        as_json({"current_page": 1, "last_page": 1, "data": [{"id": 1}]}),
        html("<p>Maintenance</p>"),
        Answer(b"not here", 404, "text/plain"),
    ],
)
def test_an_unexpected_json_shape_halts_the_run_with_an_alert_instead_of_crashing(
    crawler: Crawler, site: Site, answer: Answer
) -> None:
    site.serve("/tenders", html(APP))
    site.serve(ACTIVE_TENDERS, answer)

    row = crawler(active_work(None, everything))

    assert row.status == "HALTED"
    assert (row.notes or "").startswith("RESPONSE_SHAPE: ")
    assert ACTIVE_TENDERS in (row.notes or "")
    assert _alerts("portal_halted") == [
        ("telegram", "OWNER"),
        ("email", "SYSTEM_ADMIN"),
    ]
    assert Tender.objects.count() == 0


def test_one_unreadable_tender_is_skipped_with_one_schema_drift_alert(
    crawler: Crawler, site: Site
) -> None:
    records = load(SYSTEM)["data"][:3]
    records[1]["close_at"] = None
    first, second = page_of(records, 1, 2), page_of(records, 2, 2)
    serve_pages(site, first, second)
    seen: list[str] = []

    row = crawler(listing(None, seen))

    assert row.status == "SUCCEEDED"
    assert seen == [records[0]["ocid"], records[2]["ocid"]] * 2
    assert _alerts("portal_schema_drift") == [
        ("telegram", "OWNER"),
        ("email", "SYSTEM_ADMIN"),
    ]
    payload = Notification.objects.filter(template="portal_schema_drift").first()
    assert payload is not None
    assert payload.payload["portal"] == "PPIP"
    assert payload.payload["places"][0].startswith("page 1: data[1].close_at: ")
    assert len(payload.payload["places"]) == 2


# --- the high-water mark ------------------------------------------------------------------------
@pytest.mark.django_db
def test_the_last_success_is_the_newest_succeeded_listing_of_the_portal() -> None:
    def run(portal: str, mode: str, status: str, day: int) -> None:
        CrawlRun.objects.create(
            portal=portal,
            mode=mode,
            status=status,
            started_at=datetime(2026, 12, day, 0, 0, tzinfo=NAIROBI),
            tenders_new=1,  # a run that recorded nothing does not count (FR-013)
        )

    assert last_success("PPIP") is None
    run("PPIP", "MAIN", "SUCCEEDED", 10)
    run("PPIP", "CATCH_UP", "SUCCEEDED", 11)
    run("PPIP", "MAIN", "FAILED", 12)
    run("PPIP", "MAIN", "HALTED", 13)
    run("PPIP", "HISTORY", "SUCCEEDED", 14)
    run("EGP", "MAIN", "SUCCEEDED", 15)
    assert last_success("PPIP") == datetime(2026, 12, 11, 0, 0, tzinfo=NAIROBI)
