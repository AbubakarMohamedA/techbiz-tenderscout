"""The name the portal gave a file is kept for the tender bundle (§13.6)."""

from __future__ import annotations

import pytest

from tenderscout.db.models import AuditLog
from tenderscout.portals.browser import PortalBrowser
from tenderscout.portals.downloads import PortalFile
from tests.db.factories import make_tender
from tests.portals.conftest import Crawler
from tests.portals.site import PDF, Answer, Site, attachment, html

pytestmark = pytest.mark.fr("FR-031")


def test_a_download_records_the_name_the_portal_gave(
    crawler: Crawler, site: Site
) -> None:
    address = "/storage/Documents/1-tender%20notice.pdf"
    site.serve("/", html('<a id=get href="/get/77">Download Document</a>'))
    site.serve("/get/77", attachment(PDF + b" 2", "Tender No. 1.PDF"))
    site.serve(address, Answer(PDF, 200, "application/pdf"))
    tender_id = make_tender().pk

    async def work(browser: PortalBrowser) -> None:
        await browser.goto("/")
        await browser.download(address, PortalFile(tender_id, "1"))
        await browser.download(browser.page.locator("#get"), PortalFile(tender_id, "2"))

    assert crawler(work).docs_downloaded == 2
    entries = AuditLog.objects.filter(action="DOWNLOAD").order_by("id")
    names = [entry.details["name"] for entry in entries]
    assert names == ["1-tender notice.pdf", "Tender No. 1.PDF"]
