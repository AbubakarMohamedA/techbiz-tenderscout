"""The e-GP adapter (§6.2.3): the Active tab, tender notices and their documents.

    with portal_run("EGP", RunMode.MAIN) as run:
        read_active(run)

e-GP let our organisation's bot in on conditions (§3.1.1): a visible stock Chromium, a person's
pace, no login. The engine keeps them (ADR 0030). One address is opened, `/tender`; everything else
is a click, because notice addresses hold a hash only the portal can make. "Go Back" always shows
page 1 of the list, so the bot turns to a tender's page again when it needs its row (ADR 0032).
"""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import AsyncGenerator
from dataclasses import replace
from datetime import datetime
from urllib.parse import urlsplit

from asgiref.sync import sync_to_async
from django.conf import settings
from playwright.async_api import Locator

from common.logging import log_event
from common.storage import ObjectStore
from tenderscout.classify.night import Classifier
from tenderscout.db.models import Document
from tenderscout.portals import alerts, ledger
from tenderscout.portals.base import PageFailed, PortalStop, Sleep
from tenderscout.portals.browser import PortalBrowser
from tenderscout.portals.downloads import PortalFile
from tenderscout.portals.egp.listing import NOTICE_PAGE, SHOWN_JS, ActiveList
from tenderscout.portals.egp.parse import (
    DETAILS,
    PORTAL,
    NoticeRead,
    parse_notice,
    parse_shown,
)
from tenderscout.portals.egp.record import notice_version, store_notice, with_notice
from tenderscout.portals.engine import Work, crawl
from tenderscout.portals.gate import CategoryGate
from tenderscout.portals.one import find
from tenderscout.portals.records import store_tender
from tenderscout.portals.types import TenderDetail, TenderStub
from tenderscout.portals.wanted import Chooser, Wanted, chooser
from tenderscout.scheduling.runs import PortalRun, RunStatus

EGP_URL = "https://egpkenya.go.ke"
NOTICE_ROUTE = "/tender/before-view-tender-notice/"

logger = logging.getLogger("tenderscout.portals")


class EgpAdapter:
    portal = PORTAL

    def __init__(self, browser: PortalBrowser) -> None:
        self._browser = browser
        self._list = ActiveList(browser)
        self._drift: list[str] = []  # notices that could not be read in full

    async def open(self) -> None:
        """The Tenders page: the only address the bot types."""
        await self._list.open()

    async def list_tenders(
        self, tab: str, since: datetime | None
    ) -> AsyncGenerator[TenderStub]:
        """Every active tender. `since` is not used: the list does not say when a tender was
        published, so no page shows that the rest is old."""
        if tab != "active":
            raise ValueError(f"this reads the active tab only, not {tab!r}")
        async for stub in self._list.tenders():
            yield stub

    async def read_notice(self, stub: TenderStub) -> TenderStub:
        """The tender completed by its notice, for the category gate and the classifier.
        Nothing is recorded or downloaded. If the notice does not open, the tender as listed."""
        try:
            read, _ = await self._open_notice(stub)
        except PageFailed as exc:
            _log("notice.not_read", stub.portal_key, exc)
            return stub
        return replace(with_notice(stub, read), url=self._browser.page.url)

    async def record(self, stub: TenderStub) -> tuple[int, bool]:
        """The tender's row id, and whether it is new."""
        tender_id, created = await sync_to_async(store_tender)(stub)
        if created:
            await sync_to_async(self._browser.run.progress)(tenders_new=1)
        return tender_id, created

    async def fetch_detail(self, stub: TenderStub) -> TenderDetail:
        """Open the notice from its row, record the tender and save the page as PDF. The
        browser stays on the notice."""
        read, shown = await self._open_notice(stub)
        stub = replace(with_notice(stub, read), url=self._browser.page.url)
        tender_id, created = await self.record(stub)
        key = f"{stub.portal_key}:notice:{notice_version(stub)}"
        pdf = await self._browser.save_page(
            PortalFile(tender_id, key, "Tender notice", "NOTICE")
        )
        await sync_to_async(store_notice)(tender_id, read.notice, shown, pdf)
        return TenderDetail(stub, tender_id, created)

    async def fetch_documents(self, detail: TenderDetail) -> list[Document]:
        """Attachments on the notice page, then the document of the tender's row. Some tenders
        have neither. A file is fetched again only after its notice changed (R8)."""
        stub = detail.stub
        version = notice_version(stub)
        found: list[Document] = []
        if self._on_notice():
            links = self._browser.page.locator(NOTICE_PAGE).locator("a, button")
            links = links.filter(has_text=re.compile("download", re.IGNORECASE))
            for index in range(await links.count()):
                link = links.nth(index)
                title = (await link.inner_text()).strip()
                key = f"{stub.portal_key}:attachment-{index + 1}:{version}"
                file = PortalFile(detail.tender_id, key, title, "OTHER")
                found += await self._download(link, file)
        link = (await self._list.row(stub)).get_by_title("Download Document")
        if await link.count():
            key = f"{stub.portal_key}:document:{version}"
            file = PortalFile(
                detail.tender_id, key, "Tender document", "TENDER_DOCUMENT"
            )
            found += await self._download(link, file)
        return found

    async def report(self) -> None:
        """One alert for everything this run could not read."""
        drift = self._list.drift + self._drift
        if drift:
            await sync_to_async(alerts.schema_drift)(self._browser.run, drift)

    # --- the notice --------------------------------------------------------------------------
    async def _open_notice(self, stub: TenderStub) -> tuple[NoticeRead, dict[str, str]]:
        """Click to the notice from the tender's row: what it says, and the fields it shows."""
        row = await self._list.row(stub)
        self._list.left()
        path = f"{DETAILS}/0/{stub.portal_key}/"
        await self._browser.click(row.get_by_title("View Tender Notice"), expects=path)
        shown = await self._shown_fields()
        return await self._read_notice(stub, path, shown), shown

    def _on_notice(self) -> bool:
        return urlsplit(self._browser.page.url).path.startswith(NOTICE_ROUTE)

    async def _shown_fields(self) -> dict[str, str]:
        groups = self._browser.page.locator(f"{NOTICE_PAGE} .form-group")
        pairs: list[list[str]] = await groups.evaluate_all(SHOWN_JS)
        return {
            " ".join(label.split()).removesuffix(":").strip(): " ".join(value.split())
            for label, value in pairs
        }

    async def _read_notice(
        self, stub: TenderStub, path: str, shown: dict[str, str]
    ) -> NoticeRead:
        """From the page's JSON, else from the page itself."""
        data = await self._browser.read(path)
        drift: tuple[str, ...] = ()
        try:
            read = parse_notice(data.responses[-1].body if data.responses else None)
        except PortalStop as unread:
            if not shown:
                raise
            drift, read = (str(unread),), parse_shown(shown)
        self._drift += [f"tender {stub.portal_key}: {p}" for p in (*drift, *read.drift)]
        return read

    async def _download(self, link: Locator, file: PortalFile) -> list[Document]:
        """One that cannot be had is logged and counted, and the others still come."""
        try:
            return [await self._browser.download(link, file)]
        except PageFailed as exc:
            _log("document.not_downloaded", file.portal_doc_id, exc)
            return []


def _log(event: str, item: str, exc: Exception) -> None:
    log_event(
        logger,
        event,
        level=logging.WARNING,
        portal=PORTAL,
        item=item,
        reason=str(exc),
    )


def active_work(
    wanted: Wanted | Chooser,
    gate: CategoryGate | None = None,
    pipeline: ledger.Pipeline = ledger.to_processor,
) -> Work:
    """Record what the gate admits, and read the notice of what is wanted. The read-once ledger
    says from the list row and the notice whether a tender is new or changed; only then are its
    files fetched, from the notice page (§8.4). After the list, those tenders go on to the
    `pipeline`, soonest closing first. Without a gate only wanted tenders are recorded."""
    choice = chooser(wanted, record_others=gate is not None)

    async def work(browser: PortalBrowser) -> None:
        adapter = EgpAdapter(browser)
        await adapter.open()
        ready: list[ledger.Verdict] = []
        read = adapter.read_notice
        async for stub in adapter.list_tenders("active", None):
            admitted = await gate.admit(stub, read) if gate else stub
            if admitted and await choice.choose(admitted, adapter.record, read):
                ready += await _fetch(adapter, admitted)
        if late := await choice.late(browser.run):
            await adapter.open()  # the page may have stood still for half an hour
            for stub in late:
                ready += await _fetch(adapter, stub)
        await adapter.report()
        for work in ledger.soonest_first(ready):
            await sync_to_async(pipeline)(work)

    return work


async def _fetch(adapter: EgpAdapter, stub: TenderStub) -> list[ledger.Verdict]:
    """The notice, the files if it is new or changed, and the pipeline's work if any."""
    try:
        detail = await adapter.fetch_detail(stub)
        verdict = await sync_to_async(ledger.check)(detail.tender_id, detail.stub)
        if verdict.needs_documents:
            await adapter.fetch_documents(detail)
    except PageFailed as exc:  # still on the list tomorrow
        _log("tender.not_read", stub.portal_key, exc)
        return []
    work = await sync_to_async(ledger.done)(verdict)
    return [work] if work else []


def one_work(key: str, pipeline: ledger.Pipeline = ledger.to_processor) -> Work:
    """Find one tender in the list, and fetch it as a nightly run would."""

    async def work(browser: PortalBrowser) -> None:
        adapter = EgpAdapter(browser)
        await adapter.open()
        if stub := await find(adapter.list_tenders("active", None), key, browser.run):
            for work in await _fetch(adapter, stub):
                await sync_to_async(pipeline)(work)

    return work


def read_active(  # noqa: PLR0913  (all by name)
    run: PortalRun,
    *,
    wanted: Wanted | None = None,
    pipeline: ledger.Pipeline = ledger.to_processor,
    base_url: str = EGP_URL,
    store: ObjectStore | None = None,
    sleep: Sleep = asyncio.sleep,
) -> bool:
    """The daily e-GP discovery (§8.1). The classifier chooses, unless `wanted` is given.
    False when the adapter is switched off (§3.1.1) or a stop condition halted the run."""
    if _switched_off(run):
        return False
    gate = CategoryGate(settings.TENDERSCOUT_CONFIG.keywords, run.row.pk)
    work = active_work(wanted or Classifier(sleep), gate, pipeline)
    return crawl(run, base_url, work, store=store, sleep=sleep)


def read_one(
    run: PortalRun,
    key: str,
    *,
    base_url: str = EGP_URL,
    store: ObjectStore | None = None,
    sleep: Sleep = asyncio.sleep,
) -> bool:
    """Fetch the tender with this Tender ID now, for /promote (§9.1)."""
    if _switched_off(run):
        return False
    return crawl(run, base_url, one_work(key), store=store, sleep=sleep)


def _switched_off(run: PortalRun) -> bool:
    if settings.TENDERSCOUT_ENV.crawl.egp_enabled:
        return False
    run.finish(RunStatus.SKIPPED, "e-GP is switched off (EGP_ENABLED=false)")
    return True
