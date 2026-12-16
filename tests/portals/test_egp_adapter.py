"""The e-GP adapter (§6.2.3) end to end: a real, visible Chromium (on Xvfb) clicks through a copy
of the portal's pages on 127.0.0.1, answered from the recorded fixtures."""

from __future__ import annotations

import hashlib
import re

import pytest

from tenderscout.db.models import (
    AuditLog,
    Document,
    Notification,
    Tender,
    TenderSource,
)
from tenderscout.portals.base import PageFailed
from tenderscout.portals.browser import PortalBrowser
from tenderscout.portals.egp.adapter import EgpAdapter
from tenderscout.portals.types import TenderStub
from tests.portals.conftest import Clock, Crawler
from tests.portals.egp_site import (
    ATTACHMENT,
    CATERING,
    PACK,
    TYRES,
    WORKS,
    EgpSite,
    Run,
)
from tests.portals.site import as_json

pytestmark = [pytest.mark.fr("FR-011"), pytest.mark.usefixtures("virtual_display")]


# --- the notice: by clicking only ---------------------------------------------------------------
def test_the_notice_is_reached_by_clicking_and_its_address_is_never_built(
    run: Run, egp: EgpSite, addresses: list[str]
) -> None:
    row = run(WORKS, CATERING)

    assert row.status == "SUCCEEDED"
    assert (egp.opened(WORKS), egp.opened(CATERING)) == (1, 1)
    # The bot opened one address itself; everything else was a click.
    assert addresses == [f"{egp.site.url}/tender"]
    assert not [r for r in egp.site.requests if "before-view" in r]
    pages = AuditLog.objects.filter(action="CRAWL", entity="page")
    visited = [p.entity_id or "" for p in pages if "before-view" in (p.entity_id or "")]
    assert len(visited) == 2
    assert all(re.search(r"/\d+/5/[0-9A-F]{64}\?flag=5$", url) for url in visited)
    source = TenderSource.objects.get(portal="EGP", portal_key=str(WORKS))
    assert source.portal_url in visited  # as the portal made it


def test_the_engine_refuses_to_open_a_hash_address(
    crawler: Crawler, egp: EgpSite
) -> None:
    async def work(browser: PortalBrowser) -> None:
        for route in ("before-view-tender-notice", "before-tender-opening-report"):
            with pytest.raises(ValueError, match="click"):
                await browser.goto(f"/tender/{route}/41495/5/ABC")

    assert crawler(work, portal="EGP").status == "SUCCEEDED"
    assert egp.site.hits == []


def test_after_a_notice_the_bot_goes_back_and_finds_its_page_again(
    run: Run, egp: EgpSite
) -> None:
    """`Go Back` always shows page 1 (recorded 15 Dec 2026)."""
    second = str(41358)
    egp.notices[int(second)] = egp.notices[CATERING]

    row = run(CATERING, int(second))  # both on page 2

    assert row.status == "SUCCEEDED"
    # 1, 2 (first notice), back to 1 and 2 to look for its document link, then the second.
    assert egp.pages_asked == [1, 2, 1, 2, 1, 2]
    assert Tender.objects.count() == 2


def test_a_tender_that_moved_to_the_next_page_is_found_there(
    crawler: Crawler, egp: EgpSite
) -> None:
    last_of_page_1 = egp.rows[9]["tenderdetailid"]
    egp.notices[last_of_page_1] = egp.notices[WORKS]
    stubs: list[TenderStub] = []

    async def work(browser: PortalBrowser) -> None:
        adapter = EgpAdapter(browser)
        await adapter.open()
        stubs.extend([s async for s in adapter.list_tenders("active", None)])
        egp.rows.insert(0, egp.rows[0] | {"tenderdetailid": 41600})
        (stub,) = [s for s in stubs if s.portal_key == str(last_of_page_1)]
        await adapter.fetch_detail(stub)

    assert crawler(work, portal="EGP").status == "SUCCEEDED"
    assert egp.opened(last_of_page_1) == 1


def test_a_tender_that_left_the_list_is_logged_and_the_run_goes_on(
    crawler: Crawler, egp: EgpSite
) -> None:
    async def work(browser: PortalBrowser) -> None:
        adapter = EgpAdapter(browser)
        await adapter.open()
        stubs = [s async for s in adapter.list_tenders("active", None)]
        del egp.rows[0]
        with pytest.raises(PageFailed, match="no longer"):
            await adapter.fetch_detail(stubs[0])
        await adapter.fetch_detail(stubs[5])

    assert crawler(work, portal="EGP").status == "SUCCEEDED"
    assert egp.opened(TYRES) == 1


def test_a_notice_that_fails_once_is_reloaded(
    run: Run, egp: EgpSite, clock: Clock
) -> None:
    egp.notice_answers = [as_json({}, 500)]
    row = run(WORKS)
    assert (row.status, row.errors) == ("SUCCEEDED", 1)
    assert clock.back_off == [30]
    assert Tender.objects.count() == 1


def test_a_notice_that_keeps_failing_does_not_lose_the_others(
    run: Run, egp: EgpSite
) -> None:
    egp.notice_answers = [as_json({}, 500)] * 4
    row = run(WORKS, TYRES)
    assert (row.status, row.errors) == ("SUCCEEDED", 4)
    keys = TenderSource.objects.values_list("portal_key", flat=True)
    assert list(keys) == [str(TYRES)]


# --- documents ----------------------------------------------------------------------------------
def test_the_document_is_downloaded_by_clicking_and_stored_once(
    crawler: Crawler, run: Run, egp: EgpSite
) -> None:
    first, second = run(WORKS), run(WORKS)

    assert egp.downloaded(WORKS) == 1
    assert (first.docs_downloaded, second.docs_downloaded) == (1, 0)
    document = Document.objects.get(doc_type="TENDER_DOCUMENT")
    expected = egp.file(f"{PACK}{WORKS}").body
    assert document.sha256 == hashlib.sha256(expected).hexdigest()
    assert document.storage_key.startswith("docs/egp/")
    assert document.storage_key.endswith(".zip")
    assert crawler.store.get(document.storage_key) == expected


def test_a_changed_notice_means_the_document_is_fetched_again(
    run: Run, egp: EgpSite
) -> None:
    """An extension or addendum: e-GP gives its document no number of its own."""
    run(WORKS)
    changed = egp.notices[WORKS]["respData"]
    changed["bidSubmissionEndDateTime"] = "2027-01-08T12:00:00"
    run(WORKS)

    assert egp.downloaded(WORKS) == 2
    # The same bytes: still one stored file.
    assert Document.objects.filter(doc_type="TENDER_DOCUMENT").count() == 1
    assert Document.objects.filter(doc_type="NOTICE").count() == 2


def test_a_tender_without_a_download_link_has_its_notice_only(
    run: Run, egp: EgpSite
) -> None:
    row = run(TYRES)
    assert (row.status, row.docs_downloaded, row.errors) == ("SUCCEEDED", 0, 0)
    assert [d.doc_type for d in Document.objects.all()] == ["NOTICE"]


def test_attachments_on_the_notice_page_are_downloaded_too(
    run: Run, egp: EgpSite
) -> None:
    names = ["addendum-1.pdf", "clarification.pdf"]
    egp.notices[WORKS]["respData"]["attachments"] = names
    run(WORKS)
    run(WORKS)

    assert [egp.site.count(f"{ATTACHMENT}{n}") for n in names] == [1, 1]
    assert egp.downloaded(WORKS) == 1
    assert Document.objects.exclude(doc_type="NOTICE").count() == 3


# --- what the owner hears -----------------------------------------------------------------------
def test_rows_that_cannot_be_read_give_one_alert(run: Run, egp: EgpSite) -> None:
    egp.rows[3] = egp.rows[3] | {"bidsubmissionenddate": "soon"}
    egp.rows[12] = egp.rows[12] | {"bidsubmissionenddate": "soon"}
    row = run()
    assert (row.status, row.tenders_seen) == ("SUCCEEDED", 18)
    alerts = Notification.objects.filter(template="portal_schema_drift")
    assert alerts.count() == 2  # one per recipient
    payload = alerts[0].payload
    assert payload["count"] == 2
    assert payload["places"][1].startswith("page 2: tenderDetails[2].")
