"""e-GP's conditions for our bot (§3.1.1), kept by the adapter: a visible stock browser, a person's
pace, clicks, no login, a stop on any block, and an off switch."""

from __future__ import annotations

from functools import partial
from typing import Any

import pytest
from playwright.async_api import Locator

from common.env import load_env_settings
from tenderscout.db.models import CrawlRun, Document, Notification, Tender
from tenderscout.portals.base import BrowserRefused, BrowserRules
from tenderscout.portals.egp import adapter as egp_adapter
from tenderscout.portals.egp.adapter import EGP_URL, active_work, read_active
from tenderscout.portals.ppip import adapter as ppip_adapter
from tenderscout.scheduling.runs import PortalRun, RunMode, portal_run
from tenderscout.tasks import crawl
from tests.portals.conftest import Clock, Crawler, use_crawl_settings
from tests.portals.egp_site import LIST, WORKS, EgpSite
from tests.portals.site import Answer, as_json, html
from tests.settings.envfiles import dev_values

pytestmark = pytest.mark.fr("FR-011")
visible = pytest.mark.usefixtures("virtual_display")


@pytest.fixture
def local_egp(
    monkeypatch: pytest.MonkeyPatch, crawler: Crawler, egp: EgpSite, clock: Clock
) -> EgpSite:
    """The scheduled run reads the copy on 127.0.0.1, and leaves PPIP out."""
    read = partial(
        read_active, base_url=egp.site.url, store=crawler.store, sleep=clock.sleep
    )

    def no_ppip(_run: PortalRun) -> bool:
        return True

    monkeypatch.setattr(egp_adapter, "read_active", read)
    monkeypatch.setattr(ppip_adapter, "read_active", no_ppip)
    return egp


# --- never headless -----------------------------------------------------------------------------
def test_a_headless_browser_for_egp_is_refused_when_it_would_start() -> None:
    with pytest.raises(BrowserRefused, match="headless"):
        BrowserRules("EGP", headless=True)
    visible_rules = BrowserRules("EGP", headless=False)
    with pytest.raises(BrowserRefused, match="headless"):
        visible_rules.check_user_agent("Mozilla/5.0 HeadlessChrome/160.0 Safari/537.36")


@visible
def test_headless_true_in_the_settings_does_not_reach_egp(
    local_egp: EgpSite, settings: Any
) -> None:
    use_crawl_settings(settings, headless=True, user_agent_suffix="TenderScout/1.0")
    crawl.main_run.apply(throw=True)
    assert CrawlRun.objects.get(portal="EGP").status == "SUCCEEDED"
    (user_agent,) = local_egp.site.user_agents
    assert "Headless" not in user_agent


# --- like a guest -------------------------------------------------------------------------------
@visible
def test_pages_are_clicked_at_a_persons_pace_with_the_stock_browser_and_no_login(
    crawler: Crawler, egp: EgpSite, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    clicks: list[int] = []  # how many waits came before each click
    click = Locator.click

    async def spy(self: Locator, **options: Any) -> None:
        clicks.append(len(clock.waits))
        await click(self, **options)

    monkeypatch.setattr(Locator, "click", spy)
    row = crawler(active_work(lambda s: s.portal_key == str(WORKS)), portal="EGP")

    assert row.status == "SUCCEEDED"
    # Open the notice, go back, download the document, turn to page 2: each after a wait of its
    # own. The first wait is for /tender.
    assert clicks == [2, 3, 4, 5]
    assert len(clock.pacing) == len(clock.waits) == 5
    assert all(3 <= wait <= 8 for wait in clock.waits)
    assert len(set(clock.waits)) > 1
    (user_agent,) = egp.site.user_agents
    assert "Chrome/" in user_agent
    assert "Headless" not in user_agent
    assert "TenderScout" not in user_agent
    assert not [hit for hit in egp.site.hits if "login" in hit]


# --- the off switch -----------------------------------------------------------------------------
@visible
def test_egp_is_read_by_default_every_night(local_egp: EgpSite) -> None:
    values = dev_values()
    values.pop("EGP_ENABLED", None)
    assert load_env_settings(values).crawl.egp_enabled is True

    crawl.main_run.apply(throw=True)

    row = CrawlRun.objects.get(portal="EGP")
    assert (row.status, row.tenders_seen) == ("SUCCEEDED", 20)
    # The category gate (FR-013) drops 3 Works, the stationery and the furniture. Nobody runs
    # Claude's queue here, so the classifier (FR-017) chooses none of the rest.
    assert Tender.objects.count() == 15
    assert Document.objects.count() == 0


def test_switched_off_egp_is_not_run(local_egp: EgpSite, settings: Any) -> None:
    use_crawl_settings(settings, egp_enabled=False)
    crawl.main_run.apply(throw=True)
    assert not CrawlRun.objects.filter(portal="EGP").exists()
    assert local_egp.site.hits == []


def test_the_adapter_itself_obeys_the_switch(
    crawler: Crawler, egp: EgpSite, settings: Any
) -> None:
    """Whoever calls it: a catch-up or a command must not go around the switch."""
    use_crawl_settings(settings, egp_enabled=False)
    with portal_run("EGP", RunMode.CATCH_UP) as run:
        assert read_active(run, base_url=egp.site.url, store=crawler.store) is False
    row = CrawlRun.objects.get()
    assert row.status == "SKIPPED"
    assert "EGP_ENABLED" in (row.notes or "")
    assert egp.site.hits == []


# --- stop on a block ----------------------------------------------------------------------------
@visible
@pytest.mark.parametrize(
    ("obstacle", "reason"),
    [
        (as_json({}, 403), "BLOCKED"),
        (as_json({}, 429), "BLOCKED"),
        (html("<div class='g-recaptcha' style='height:80px'>I am human</div>"), "CAPTCHA"),
        (html("<script>location.href = '/login'</script>"), "LOGIN_WALL"),
    ],
)  # fmt: skip
def test_a_block_captcha_or_login_wall_stops_egp_for_the_run(
    local_egp: EgpSite, clock: Clock, obstacle: Answer, reason: str
) -> None:
    site = local_egp.site
    site.serve("/login", html("<input type=password>"))
    if obstacle.content_type == "application/json":
        local_egp.list_answers = [obstacle]
    else:
        site.serve("/tender", obstacle)

    crawl.main_run.apply(throw=True)

    row = CrawlRun.objects.get(portal="EGP")
    assert row.status == "HALTED"
    assert (row.notes or "").startswith(f"{reason}: ")
    assert site.count("/tender") == 1  # not tried again
    assert site.count(LIST) <= 1
    assert clock.back_off == []
    alerts = Notification.objects.filter(template="portal_halted").order_by("id")
    assert [a.recipient for a in alerts] == ["OWNER", "SYSTEM_ADMIN"]


@visible
def test_a_block_in_the_middle_stops_everything_after_it(
    crawler: Crawler, egp: EgpSite
) -> None:
    egp.notice_answers = [as_json({}, 403)]
    row = crawler(active_work(lambda _: True), portal="EGP")
    assert row.status == "HALTED"
    assert egp.pages_asked == [1]
    assert Tender.objects.count() == 0


def test_the_real_address_is_egps_and_tests_cannot_open_it(crawler: Crawler) -> None:
    assert EGP_URL == "https://egpkenya.go.ke"
    with pytest.raises(BrowserRefused, match=r"127\.0\.0\.1"):
        crawler(active_work(lambda _: False), portal="EGP", base_url=EGP_URL)
    assert CrawlRun.objects.get().pages_visited == 0
