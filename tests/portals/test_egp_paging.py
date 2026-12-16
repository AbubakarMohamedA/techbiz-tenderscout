"""Paging through e-GP's Active tab (§6.2.3 steps 1 and 2), in a real, visible Chromium (on Xvfb),
on a copy of the portal's pages."""

from __future__ import annotations

import pytest

from tenderscout.portals.browser import PortalBrowser
from tenderscout.portals.egp.adapter import EgpAdapter
from tests.portals.conftest import Clock, Crawler
from tests.portals.egp_site import EgpSite, Run
from tests.portals.site import as_json

pytestmark = [pytest.mark.fr("FR-011"), pytest.mark.usefixtures("virtual_display")]


def test_the_active_tab_is_paged_through_by_clicking(
    crawler: Crawler, egp: EgpSite, addresses: list[str]
) -> None:
    seen: list[str] = []

    async def work(browser: PortalBrowser) -> None:
        adapter = EgpAdapter(browser)
        await adapter.open()
        seen.extend([s.portal_key async for s in adapter.list_tenders("active", None)])

    row = crawler(work, portal="EGP")

    assert row.status == "SUCCEEDED"
    assert seen == [str(r["tenderdetailid"]) for r in egp.rows]
    assert (row.tenders_seen, row.pages_visited) == (20, 2)
    assert egp.pages_asked == [1, 2]
    assert egp.tabs_asked == {"1"}
    assert addresses == [f"{egp.site.url}/tender"]
    keys = {o["Key"] for o in crawler.store.client.list_objects_v2(Bucket=crawler.store.bucket)["Contents"]}  # fmt: skip
    assert f"runs/{row.pk}/egp-active.png" in keys


def test_a_tender_pushed_to_the_next_page_by_a_new_one_is_listed_once(
    crawler: Crawler, egp: EgpSite
) -> None:
    seen: list[str] = []

    async def work(browser: PortalBrowser) -> None:
        adapter = EgpAdapter(browser)
        await adapter.open()
        async for stub in adapter.list_tenders("active", None):
            if not seen:
                egp.rows.insert(0, egp.rows[0] | {"tenderdetailid": 41600})
            seen.append(stub.portal_key)

    row = crawler(work, portal="EGP")

    assert len(seen) == len(set(seen)) == 20
    assert row.tenders_seen == 20
    assert egp.pages_asked == [1, 2, 3]  # the new tender made a third page


def test_only_the_active_tab_is_read_here(crawler: Crawler, egp: EgpSite) -> None:
    async def work(browser: PortalBrowser) -> None:
        with pytest.raises(ValueError, match="closed"):
            async for _ in EgpAdapter(browser).list_tenders("closed", None):
                pass

    assert crawler(work, portal="EGP").status == "SUCCEEDED"


def test_a_list_page_that_failed_is_asked_for_again_not_skipped(
    crawler: Crawler, egp: EgpSite, clock: Clock
) -> None:
    async def work(browser: PortalBrowser) -> None:
        adapter = EgpAdapter(browser)
        await adapter.open()
        seen = 0
        async for _ in adapter.list_tenders("active", None):
            if not seen:  # the next page will fail once
                egp.list_answers = [as_json({}, 500)]
            seen += 1
        assert seen == 20

    row = crawler(work, portal="EGP")

    assert (row.status, row.errors) == ("SUCCEEDED", 1)
    assert egp.pages_asked == [1, 2, 2]
    assert clock.back_off == [30]


def test_an_empty_page_in_the_middle_of_the_list_halts_the_run(
    run: Run, egp: EgpSite
) -> None:
    egp.list_answers = [as_json({"respData": {"totalCount": 977, "tenderDetails": []}})]
    row = run()
    assert row.status == "HALTED"
    assert (row.notes or "").startswith("RESPONSE_SHAPE: /api/xcommon")


def test_an_answer_for_another_page_is_not_taken_for_the_one_asked(
    crawler: Crawler, egp: EgpSite
) -> None:
    async def work(browser: PortalBrowser) -> None:
        adapter = EgpAdapter(browser)
        await adapter.open()
        await browser.page.evaluate("const turn = showList; showList = () => turn(0)")
        async for _ in adapter.list_tenders("active", None):
            pass

    row = crawler(work, portal="EGP")
    assert row.status == "HALTED"
    assert "page 2" in (row.notes or "")
