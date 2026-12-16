"""The HAR file and screenshots of each run (§6.2.1, §7 `runs/{run_id}/`), and the context."""

from __future__ import annotations

import io
import json
import zipfile
from typing import Any

import pytest
from types_boto3_s3 import S3Client

from common.storage import StorageError
from tenderscout.db.models import CrawlRun
from tenderscout.portals.browser import PortalBrowser
from tests.portals.conftest import Crawler, use_crawl_settings
from tests.portals.site import Site, html
from tests.storage.conftest import BUCKET

pytestmark = pytest.mark.fr("FR-008")

PNG = b"\x89PNG"


async def one_page(browser: PortalBrowser) -> None:
    await browser.goto("/tenders")


def test_a_har_file_is_kept_for_every_run(crawler: Crawler, site: Site) -> None:
    site.serve("/tenders", html("list"))
    row = crawler(one_page)
    assert row.har_storage_key == f"runs/{row.pk}/har.zip"
    with zipfile.ZipFile(io.BytesIO(crawler.store.get(row.har_storage_key))) as har:
        entries = json.loads(har.read("har.har"))["log"]["entries"]
    assert [e["request"]["url"] for e in entries] == [f"{site.url}/tenders"]


def test_the_first_page_of_each_list_is_photographed_once(
    crawler: Crawler, site: Site, s3: S3Client
) -> None:
    site.serve("/tenders", html("list"), html("another page"))

    async def work(browser: PortalBrowser) -> None:
        for _ in range(2):
            await browser.goto("/tenders")
            await browser.screenshot("active-p1")

    row = crawler(work)
    assert crawler.store.get(f"runs/{row.pk}/active-p1.png").startswith(PNG)
    listing = s3.list_object_versions(Bucket=BUCKET, Prefix=f"runs/{row.pk}/active")
    assert len(listing["Versions"]) == 1


def test_a_halted_run_keeps_its_har_and_last_screenshot(
    crawler: Crawler, site: Site
) -> None:
    site.serve("/tenders", html("no", 403))
    row = crawler(one_page)
    assert row.status == "HALTED"
    assert row.har_storage_key == f"runs/{row.pk}/har.zip"
    assert crawler.store.get(f"runs/{row.pk}/last.png").startswith(PNG)


def test_a_failed_run_keeps_them_too(crawler: Crawler, site: Site) -> None:
    site.serve("/tenders", html("list"))

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/tenders")
        raise RuntimeError("a bug in the adapter")

    with pytest.raises(RuntimeError):
        crawler(work)
    row = CrawlRun.objects.get()
    assert row.status == "FAILED"
    assert crawler.store.get(f"runs/{row.pk}/last.png").startswith(PNG)
    assert row.har_storage_key == f"runs/{row.pk}/har.zip"


def test_a_har_that_cannot_be_stored_does_not_hide_the_result(
    crawler: Crawler, site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_: object) -> None:
        raise StorageError("full")

    monkeypatch.setattr(crawler.store, "put", refuse)
    site.serve("/tenders", html("no", 403))
    row = crawler(one_page)
    assert row.status == "HALTED"
    assert row.har_storage_key is None


def test_the_context_is_the_one_of_the_blueprint(
    crawler: Crawler, site: Site, settings: Any
) -> None:
    use_crawl_settings(settings, user_agent_suffix="TenderScout/1.0")
    site.serve("/tenders", html("list"))
    seen: list[object] = []

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/tenders")
        seen.extend(
            await browser.page.evaluate(
                "() => [navigator.language, innerWidth, innerHeight,"
                " Intl.DateTimeFormat().resolvedOptions().timeZone]"
            )
        )

    assert crawler(work).status == "SUCCEEDED"
    assert seen == ["en-KE", 1366, 768, "Africa/Nairobi"]
    (user_agent,) = site.user_agents
    assert user_agent.startswith("Mozilla/5.0 ")
    assert user_agent.endswith(" TenderScout/1.0")
