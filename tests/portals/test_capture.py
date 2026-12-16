"""Network capture (§6.2.1): the JSON the portal's own pages load, else the DOM."""

from __future__ import annotations

import pytest

from tenderscout.db.models import AuditLog
from tenderscout.portals.base import PageFailed
from tenderscout.portals.browser import PageData, PortalBrowser
from tests.portals.conftest import Clock, Crawler
from tests.portals.site import Answer, Site, as_json, html

pytestmark = pytest.mark.fr("FR-008")

LIST = "/api/xcommon/get-list"
APP = """
<button id=next onclick="load(2)">next</button><ul id=list></ul>
<script>
async function load(page) {
  const answer = await fetch('/api/xcommon/get-list?page=' + page);
  const data = await answer.json();
  document.getElementById('list').textContent = data.page;
}
setTimeout(() => load(1), 100);
</script>"""


def test_captured_json_is_kept_for_the_parsers(crawler: Crawler, site: Site) -> None:
    site.serve("/tender", html(APP))
    site.serve(LIST, as_json({"page": 1}), as_json({"page": 2}))
    seen: list[PageData] = []

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/tender")
        seen.append(await browser.read(LIST))
        await browser.click(browser.page.locator("#next"))
        seen.append(await browser.read(LIST))

    assert crawler(work).status == "SUCCEEDED"
    first, second = seen
    assert [r.body for r in first.responses] == [{"page": 1}]
    assert (first.responses[0].method, first.responses[0].status) == ("GET", 200)
    assert first.responses[0].url == f"{site.url}{LIST}?page=1"
    assert first.html is None
    assert [r.body for r in second.responses] == [{"page": 2}]  # this page's only


@pytest.mark.parametrize(
    "answer",
    [None, html("not JSON"), Answer(b"broken", 200, "application/json")],
    ids=["no call", "HTML", "broken JSON"],
)
def test_the_dom_is_used_when_no_json_was_captured(
    crawler: Crawler, site: Site, answer: Answer | None
) -> None:
    script = f"<script>fetch('{LIST}')</script>" if answer else ""
    site.serve("/tender", html(f"<table><tr><td>40448</table>{script}"))
    if answer:
        site.serve(LIST, answer)
    seen: list[PageData] = []

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/tender", expects=LIST)
        seen.append(await browser.read(LIST))

    assert crawler(work).status == "SUCCEEDED"
    assert seen[0].responses == ()
    assert "40448" in (seen[0].html or "")


def test_only_the_portals_api_is_captured(crawler: Crawler, site: Site) -> None:
    other = f"http://localhost:{site.port}{LIST}"
    site.serve(
        "/tender", html(f"<script>fetch('{other}'); fetch('/data.json')</script>")
    )
    site.serve(LIST, as_json({"from": "elsewhere"}))
    site.serve("/data.json", as_json({"not": "api"}))
    seen: list[PageData] = []

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/tender")
        seen.append(await browser.read("/"))

    crawler(work)
    assert seen[0].responses == ()


def test_an_expected_call_that_failed_is_tried_again(
    crawler: Crawler, site: Site, clock: Clock
) -> None:
    site.serve("/tender", html(APP))
    site.serve(LIST, as_json({}, 500), as_json({"page": 1}))
    seen: list[PageData] = []

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/tender", expects=LIST)
        seen.append(await browser.read(LIST))

    assert crawler(work).errors == 1
    assert clock.back_off == [30]
    assert [r.body for r in seen[0].responses] == [{"page": 1}]


def test_an_adapter_can_call_the_api_from_inside_the_page(
    crawler: Crawler, site: Site, clock: Clock
) -> None:
    site.serve("/tender", html("app"))
    site.serve(LIST, as_json({"page": 1}))

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/tender")
        await browser.visit(
            lambda: browser.page.evaluate(f"() => fetch('{LIST}').then(r => r.text())"),
            expects=LIST,
        )
        assert (await browser.read(LIST)).responses[0].body == {"page": 1}

    row = crawler(work)
    assert row.pages_visited == 2
    assert len(clock.pacing) == 2


def test_a_page_that_never_goes_quiet_is_still_read(
    crawler: Crawler, site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("tenderscout.portals.network.QUIET_TIMEOUT_S", 1)
    site.serve("/ping", html("pong"))
    site.serve(
        "/tender",
        html("<p id=ok>list</p><script>setInterval(() => fetch('/ping'), 50)</script>"),
    )

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/tender")
        assert await browser.page.locator("#ok").count() == 1

    assert crawler(work).status == "SUCCEEDED"


def test_every_page_read_is_in_the_audit_log(crawler: Crawler, site: Site) -> None:
    site.serve("/tender", html("list"))

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/tender")
        with pytest.raises(PageFailed):
            await browser.goto("/gone")

    row = crawler(work)
    entry = AuditLog.objects.get()
    assert (entry.action, entry.actor, entry.entity) == ("CRAWL", "SYSTEM", "page")
    assert entry.entity_id == f"{site.url}/tender"
    assert entry.details == {"portal": "PPIP", "run_id": row.pk}
