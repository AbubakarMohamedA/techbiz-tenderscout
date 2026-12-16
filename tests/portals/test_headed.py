"""e-GP's conditions (§3.1.1) in the engine itself: a visible window and the stock browser. The
window opens on a virtual display (Xvfb), as on the server."""

from __future__ import annotations

from typing import Any

import pytest

from tenderscout.db.models import CrawlRun
from tenderscout.portals.base import BrowserRefused
from tenderscout.portals.browser import PortalBrowser
from tests.portals.conftest import Crawler, use_crawl_settings
from tests.portals.site import Site, html

pytestmark = pytest.mark.fr("FR-008")


async def one_page(browser: PortalBrowser) -> None:
    await browser.goto("/tender")


@pytest.mark.usefixtures("virtual_display")
def test_egp_gets_a_visible_stock_browser_whatever_the_settings_say(
    crawler: Crawler, site: Site, settings: Any
) -> None:
    use_crawl_settings(settings, headless=True, user_agent_suffix="TenderScout/1.0")
    site.serve("/tender", html("list"))
    assert crawler(one_page, portal="EGP").status == "SUCCEEDED"
    (user_agent,) = site.user_agents
    assert "Headless" not in user_agent
    assert "Chrome/" in user_agent
    assert "TenderScout" not in user_agent


@pytest.mark.usefixtures("no_desktop")
def test_without_a_display_egp_is_not_read_at_all(crawler: Crawler, site: Site) -> None:
    with pytest.raises(BrowserRefused, match="Xvfb"):
        crawler(one_page, portal="EGP")
    assert CrawlRun.objects.get().status == "FAILED"
    assert site.hits == []
