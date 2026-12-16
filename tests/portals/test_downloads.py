"""Downloads (§6.2.1, §3.1 R8): saved, hashed, uploaded, and never fetched twice."""

from __future__ import annotations

import pytest

from common.storage import sha256_hex
from tenderscout.db.models import AuditLog, Document
from tenderscout.portals.base import PageFailed
from tenderscout.portals.browser import PortalBrowser
from tenderscout.portals.downloads import PortalFile, extension
from tests.db.factories import make_tender
from tests.portals.conftest import Clock, Crawler
from tests.portals.site import PDF, Answer, Site, as_json, attachment, html, redirect

pytestmark = pytest.mark.fr("FR-008")

FILE = "/storage/Documents/1-tender.pdf"


def wanted(doc_id: str = "77", tender_id: int | None = None) -> PortalFile:
    return PortalFile(
        tender_id=tender_id or make_tender().pk,
        portal_doc_id=doc_id,
        title="Tender Document",
        doc_type="TENDER_DOCUMENT",
    )


def test_a_clicked_download_is_saved_hashed_and_uploaded(
    crawler: Crawler, site: Site
) -> None:
    site.serve("/", html('<a id=get href="/get/77">Download Document</a>'))
    site.serve("/get/77", attachment(PDF, "Tender No. 1.PDF"))
    file = wanted()

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/")
        await browser.download(browser.page.locator("#get"), file)

    row = crawler(work)
    assert (row.status, row.docs_downloaded) == ("SUCCEEDED", 1)
    document = Document.objects.get()
    assert document.sha256 == sha256_hex(PDF)
    assert document.storage_key.startswith("docs/ppip/")
    assert document.storage_key.endswith(f"/{file.tender_id}/{sha256_hex(PDF)}.pdf")
    assert crawler.store.get(document.storage_key) == PDF
    assert (document.portal, document.portal_doc_id) == ("PPIP", "77")
    assert (document.title, document.doc_type) == ("Tender Document", "TENDER_DOCUMENT")
    assert document.source_url == f"{site.url}/get/77"
    entry = AuditLog.objects.get(action="DOWNLOAD")
    assert (entry.entity, entry.entity_id) == ("document", str(document.pk))
    assert entry.details["tender_id"] == file.tender_id
    assert entry.details["sha256"] == document.sha256


def test_a_file_with_a_known_address_is_downloaded_in_the_browser(
    crawler: Crawler, site: Site, clock: Clock
) -> None:
    site.serve("/", html("app"))
    site.serve(FILE, Answer(PDF, 200, "application/pdf"))
    file = wanted()

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/")
        await browser.download(FILE, file)

    assert crawler(work).docs_downloaded == 1
    document = Document.objects.get()
    assert document.source_url == f"{site.url}{FILE}"
    assert crawler.store.get(document.storage_key) == PDF
    assert len(clock.pacing) == 2  # a download is paced as well


def test_the_same_file_is_never_downloaded_twice(
    crawler: Crawler, site: Site, clock: Clock
) -> None:
    site.serve("/", html("app"))
    site.serve(FILE, Answer(PDF, 200, "application/pdf"))
    file = wanted()
    ids: list[int] = []

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/")
        for _ in range(2):
            ids.append((await browser.download(FILE, file)).pk)

    assert crawler(work).docs_downloaded == 1
    assert crawler(work).docs_downloaded == 0  # nor in a later run
    assert site.count(FILE) == 1
    assert len(set(ids)) == 1
    assert len(clock.pacing) == 3


def test_the_same_content_under_another_id_is_stored_once(
    crawler: Crawler, site: Site
) -> None:
    site.serve("/", html("app"))
    for name in ("/a.pdf", "/b.pdf"):
        site.serve(name, Answer(PDF, 200, "application/pdf"))
    tender_id = make_tender().pk

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/")
        await browser.download("/a.pdf", wanted_in(tender_id, "1"))
        await browser.download("/b.pdf", wanted_in(tender_id, "2"))

    crawler(work)
    crawler(work)
    assert Document.objects.count() == 1
    assert (site.count("/a.pdf"), site.count("/b.pdf")) == (1, 1)


def wanted_in(tender_id: int, doc_id: str) -> PortalFile:
    return wanted(doc_id, tender_id)


def test_a_refused_download_halts_the_run(
    crawler: Crawler, site: Site, clock: Clock
) -> None:
    site.serve("/", html("app"))
    site.serve(FILE, html("no", 403))
    file = wanted()

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/")
        await browser.download(FILE, file)

    assert crawler(work).status == "HALTED"
    assert site.count(FILE) == 1
    assert clock.back_off == []
    assert Document.objects.count() == 0


def test_a_refused_click_halts_the_run_at_once(crawler: Crawler, site: Site) -> None:
    site.serve("/", html("<button id=get onclick=\"fetch('/api/file')\">get</button>"))
    site.serve("/api/file", as_json([], 429))
    file = wanted()

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/")
        await browser.download(browser.page.locator("#get"), file)

    assert crawler(work).status == "HALTED"
    assert site.count("/api/file") == 1


def test_a_login_page_is_never_stored_as_a_document(
    crawler: Crawler, site: Site
) -> None:
    site.serve("/", html("app"))
    site.serve(FILE, redirect("/login"))
    site.serve("/login", html("log in"))
    file = wanted()

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/")
        await browser.download(FILE, file)

    assert crawler(work).status == "HALTED"
    assert Document.objects.count() == 0


def test_a_download_that_fails_is_tried_again(
    crawler: Crawler, site: Site, clock: Clock
) -> None:
    site.serve("/", html("app"))
    site.serve(
        FILE,
        html("down", 502),
        Answer(b"", 200, "application/pdf"),
        Answer(PDF, 200, "application/pdf"),
    )
    file = wanted()

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/")
        await browser.download(FILE, file)

    row = crawler(work)
    assert (row.docs_downloaded, row.errors) == (1, 2)
    assert clock.back_off == [30, 120]


def test_a_click_that_gives_no_file_is_an_error(
    crawler: Crawler, site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("tenderscout.portals.fetch.DOWNLOAD_START_S", 0.2)
    site.serve("/", html("<button id=get>get</button>"))
    file = wanted()

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/")
        with pytest.raises(PageFailed, match="no file"):
            await browser.download(browser.page.locator("#get"), file)

    assert crawler(work).errors == 4


@pytest.mark.parametrize(
    ("name", "expected"),
    [("a.DOCX", "docx"), ("no extension", "bin"), ("x.we?rd-long-ext", "bin")],
)
def test_the_extension_comes_from_the_file_name(name: str, expected: str) -> None:
    assert extension(name) == expected
