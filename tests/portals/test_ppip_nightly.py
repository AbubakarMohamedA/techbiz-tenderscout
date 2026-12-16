"""The scheduled main run reads PPIP's active tenders (§8.1) with the adapter, back to the last
successful run minus two days (§8.5). The site on 127.0.0.1 stands in for tenders.go.ke."""

from __future__ import annotations

from datetime import datetime
from functools import partial
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

import pytest

from tenderscout.db.models import CrawlRun, Document, Tender
from tenderscout.portals.base import BrowserRefused
from tenderscout.portals.egp import adapter as egp
from tenderscout.portals.ppip import adapter as ppip
from tenderscout.portals.ppip.adapter import ACTIVE_TENDERS, PPIP_URL
from tenderscout.scheduling.runs import PortalRun
from tenderscout.tasks import crawl
from tests.portals.conftest import Clock, Crawler
from tests.portals.ppip_data import PAGE_1, PAGE_2, load
from tests.portals.site import Site, as_json, html

pytestmark = pytest.mark.fr("FR-009")

NAIROBI = ZoneInfo("Africa/Nairobi")


@pytest.fixture
def local_ppip(
    monkeypatch: pytest.MonkeyPatch, crawler: Crawler, site: Site, clock: Clock
) -> Site:
    read = partial(
        ppip.read_active, base_url=site.url, store=crawler.store, sleep=clock.sleep
    )
    monkeypatch.setattr(ppip, "read_active", read)

    def no_egp(_run: PortalRun) -> bool:
        return True

    monkeypatch.setattr(egp, "read_active", no_egp)  # its own tests: test_egp_*.py
    site.serve("/tenders", html("<div id=app></div>"))
    site.serve(ACTIVE_TENDERS, as_json(load(PAGE_1)), as_json(load(PAGE_2)))
    return site


def test_the_main_run_lists_ppip_back_to_the_last_success_minus_2_days(
    local_ppip: Site,
) -> None:
    CrawlRun.objects.create(
        portal="PPIP",
        mode="MAIN",
        status="SUCCEEDED",
        started_at=datetime(2026, 12, 18, 1, 0, tzinfo=NAIROBI),
        tenders_new=5,  # it recorded tenders, so it counts (ADR 0034)
    )

    crawl.main_run.apply(throw=True)

    ppip_run = CrawlRun.objects.filter(portal="PPIP").latest("id")
    assert (ppip_run.status, ppip_run.tenders_seen) == ("SUCCEEDED", 50)
    assert ppip_run.pages_visited == 3  # the app's page, then two pages of the list
    asked = [
        parse_qs(urlsplit(r).query)["page"]
        for r in local_ppip.requests
        if r.startswith(ACTIVE_TENDERS)
    ]
    assert asked == [["1"], ["2"]]


def test_without_an_answer_from_claude_the_night_records_tenders_but_downloads_nothing(
    local_ppip: Site,
) -> None:
    crawl.main_run.apply(throw=True)

    assert Tender.objects.count() > 0  # what the category gate keeps (FR-013)
    assert Document.objects.count() == 0
    assert not [p for p in local_ppip.hits if p.startswith("/storage/")]


def test_the_real_address_is_the_portals_and_tests_cannot_open_it(
    crawler: Crawler, site: Site
) -> None:
    assert PPIP_URL == "https://tenders.go.ke"

    with pytest.raises(BrowserRefused, match=r"127\.0\.0\.1"):
        crawler(ppip.active_work(None, ppip.nothing_yet), base_url=PPIP_URL)

    run = CrawlRun.objects.get()
    assert (run.status, run.pages_visited) == ("FAILED", 0)
    assert site.hits == []
