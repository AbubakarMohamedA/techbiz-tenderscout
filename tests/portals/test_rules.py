"""Pacing (§3.1 R1) and who may run headless or add to the user agent (§3.1.1, R5)."""

from __future__ import annotations

import asyncio
from dataclasses import replace

import pytest
from django.conf import settings

from tenderscout.portals.base import BrowserRefused, BrowserRules, Pacer
from tenderscout.portals.browser import PortalBrowser
from tests.portals.conftest import Clock, Crawler
from tests.portals.site import Site, html

pytestmark = pytest.mark.fr("FR-008")


def test_waits_are_between_the_minimum_and_the_maximum(clock: Clock) -> None:
    pacer = Pacer(3, 8, clock.sleep)

    async def many() -> None:
        for _ in range(300):
            await pacer.wait()

    asyncio.run(many())
    assert len(clock.waits) == 300
    assert all(3 <= wait <= 8 for wait in clock.waits)
    assert max(clock.waits) - min(clock.waits) > 3  # random, not a fixed beat


def test_every_page_of_a_run_is_paced(
    crawler: Crawler, site: Site, clock: Clock
) -> None:
    site.serve("/", html("<a id=next href=/two>next</a>"))
    site.serve("/two", html("two"))

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/")
        await browser.click(browser.page.locator("#next"))
        await browser.goto("/two")

    row = crawler(work)
    assert (row.status, row.pages_visited, row.errors) == ("SUCCEEDED", 3, 0)
    assert len(clock.waits) == 3
    assert all(3 <= wait <= 8 for wait in clock.waits)


@pytest.mark.parametrize(("low", "high"), [(1, 8), (0, 0), (6, 4)])
def test_pacing_faster_than_rule_r1_is_refused(
    clock: Clock, low: float, high: float
) -> None:
    with pytest.raises(ValueError, match="3 s"):
        Pacer(low, high, clock.sleep)


def test_egp_can_never_be_headless() -> None:
    with pytest.raises(BrowserRefused, match="headless"):
        BrowserRules(portal="EGP", headless=True)


def test_egp_never_gets_a_user_agent_suffix() -> None:
    with pytest.raises(BrowserRefused, match="user agent"):
        BrowserRules(portal="EGP", headless=False, user_agent_suffix="TenderScout/1.0")


def test_the_settings_choose_for_ppip_only() -> None:
    config = replace(
        settings.TENDERSCOUT_ENV.crawl, headless=True, user_agent_suffix="Bot/1.0"
    )
    ppip = BrowserRules.from_settings("PPIP", config)
    assert (ppip.headless, ppip.user_agent_suffix) == (True, "Bot/1.0")
    egp = BrowserRules.from_settings("EGP", config)
    assert (egp.headless, egp.user_agent_suffix) == (False, "")
    visible = BrowserRules.from_settings("PPIP", replace(config, headless=False))
    assert visible.headless is False


def test_a_browser_that_turns_out_headless_is_refused_for_egp() -> None:
    rules = BrowserRules(portal="EGP", headless=False)
    rules.check_user_agent("Mozilla/5.0 Chrome/160.0.0.0 Safari/537.36")
    with pytest.raises(BrowserRefused, match="headless"):
        rules.check_user_agent("Mozilla/5.0 HeadlessChrome/160.0.0.0 Safari/537.36")


def test_an_unknown_portal_is_refused() -> None:
    with pytest.raises(ValueError, match="unknown portal"):
        BrowserRules(portal="OTHER", headless=False)
