"""Back-off and circuit breaker (§3.1 R7)."""

from __future__ import annotations

import pytest

from tenderscout.db.models import CrawlRun, Notification
from tenderscout.portals.base import CircuitOpen, PageFailed
from tenderscout.portals.browser import PortalBrowser
from tests.portals.conftest import Clock, Crawler
from tests.portals.site import Site, html

pytestmark = pytest.mark.fr("FR-008")

DOWN = html("Service unavailable", 503)


def test_back_off_is_30_s_then_2_min_then_10_min(
    crawler: Crawler, site: Site, clock: Clock
) -> None:
    site.serve("/tenders", DOWN)

    async def work(browser: PortalBrowser) -> None:
        with pytest.raises(PageFailed, match="HTTP 503 from /tenders"):
            await browser.goto("/tenders")

    row = crawler(work)
    assert clock.back_off == [30, 120, 600]
    assert site.count("/tenders") == 4  # the first try and at most 3 retries
    assert (row.status, row.errors, row.pages_visited) == ("SUCCEEDED", 4, 0)


def test_a_page_that_recovers_is_read(
    crawler: Crawler, site: Site, clock: Clock
) -> None:
    site.serve("/tenders", DOWN, html("<p id=ok>list</p>"))

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/tenders")
        assert await browser.page.locator("#ok").count() == 1

    row = crawler(work)
    assert clock.back_off == [30]
    assert len(clock.pacing) == 2
    assert (row.status, row.errors, row.pages_visited) == ("SUCCEEDED", 1, 1)


def test_circuit_breaker_opens_after_10_consecutive_errors(
    crawler: Crawler, site: Site, clock: Clock
) -> None:
    site.serve("/tenders", DOWN)

    async def work(browser: PortalBrowser) -> None:
        for _ in range(100):
            try:
                await browser.goto("/tenders")
            except PageFailed:
                continue

    with pytest.raises(CircuitOpen):
        crawler(work)
    row = CrawlRun.objects.get()
    assert (row.status, row.notes, row.errors) == ("FAILED", "CircuitOpen", 10)
    assert site.count("/tenders") == 10
    assert clock.back_off == [30, 120, 600, 30, 120, 600, 30]
    assert Notification.objects.count() == 0  # not a block by the portal


def test_a_page_that_works_restarts_the_count(crawler: Crawler, site: Site) -> None:
    site.serve("/bad", DOWN)
    site.serve("/good", html("good"))

    async def work(browser: PortalBrowser) -> None:
        for _ in range(3):
            with pytest.raises(PageFailed):
                await browser.goto("/bad")
            await browser.goto("/good")

    row = crawler(work)
    assert (row.status, row.errors) == ("SUCCEEDED", 12)


def test_a_missing_page_is_not_asked_for_again(
    crawler: Crawler, site: Site, clock: Clock
) -> None:
    async def work(browser: PortalBrowser) -> None:
        with pytest.raises(PageFailed, match="HTTP 404"):
            await browser.goto("/gone")

    assert crawler(work).errors == 1
    assert site.count("/gone") == 1
    assert clock.back_off == []


def test_a_failed_click_is_repeated_without_building_the_address(
    crawler: Crawler, site: Site, clock: Clock
) -> None:
    site.serve("/", html("<a id=notice href=/notice/7/hash>notice</a>"))
    site.serve("/notice/7/hash", DOWN, html("<p id=ok>notice</p>"))

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/")
        await browser.click(browser.page.locator("#notice"))
        assert await browser.page.locator("#ok").count() == 1

    assert crawler(work).pages_visited == 2
    assert clock.back_off == [30]


def test_a_closed_browser_is_not_retried(crawler: Crawler, clock: Clock) -> None:
    async def work(browser: PortalBrowser) -> None:
        await browser.page.close()
        await browser.goto("/")

    with pytest.raises(PageFailed, match="closed"):
        crawler(work)
    assert clock.back_off == []
