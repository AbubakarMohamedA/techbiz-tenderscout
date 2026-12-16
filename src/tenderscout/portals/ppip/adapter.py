"""The PPIP adapter (§6.2.2): active tenders, their record and their documents.

    with portal_run("PPIP", RunMode.MAIN) as run:
        read_active(run)

The app's page is opened first; then `/api/active-tenders` is fetched from inside it, 50 a page,
newest first, until a page holds only tenders published before the last successful run minus two
days and every open tender in the read-once ledger has been listed (ADR 0036). The list JSON already
has every field of §4.1.2, documents included, so there is no detail page to open (ADR 0031). The
category gate decides which tenders are recorded (ADR 0034), and the classifier which of those get
their documents (ADR 0037).
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncGenerator
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlencode, urlsplit

from asgiref.sync import sync_to_async
from django.conf import settings
from django.utils import timezone

from common.logging import log_event
from common.storage import ObjectStore
from tenderscout.classify.night import Classifier
from tenderscout.db.models import CrawlRun, Document
from tenderscout.portals import alerts, ledger
from tenderscout.portals.base import PageFailed, PortalStop, Sleep, StopReason
from tenderscout.portals.browser import PortalBrowser
from tenderscout.portals.downloads import PortalFile
from tenderscout.portals.engine import Work, crawl
from tenderscout.portals.gate import CategoryGate
from tenderscout.portals.one import find
from tenderscout.portals.ppip.parse import (
    ACTIVE_TENDERS,
    PORTAL,
    ActivePage,
    parse_active_page,
)
from tenderscout.portals.records import store_tender
from tenderscout.portals.types import TenderDetail, TenderStub
from tenderscout.portals.wanted import Chooser, Wanted, chooser, nothing_yet
from tenderscout.scheduling.runs import PortalRun, RunMode, RunStatus

PPIP_URL = "https://tenders.go.ke"
LIST_PAGE = "/tenders"
PER_PAGE = 50
OVERLAP = timedelta(days=2)  # §6.2.2 step 2, §8.5
LISTING_MODES = (RunMode.MAIN, RunMode.CATCH_UP)

# The page asks, as its own app does; the answer is read from the captured traffic.
FETCH_JSON_JS = """async (url) => {
  const answer = await fetch(url, {headers: {Accept: 'application/json'}});
  await answer.text();
  return answer.status;
}"""

logger = logging.getLogger("tenderscout.portals")

__all__ = [
    "ACTIVE_TENDERS",
    "PPIP_URL",
    "PpipAdapter",
    "active_work",
    "last_success",
    "nothing_yet",
    "read_active",
    "read_one",
]


class PpipAdapter:
    portal = PORTAL

    def __init__(self, browser: PortalBrowser) -> None:
        self._browser = browser

    async def open(self) -> None:
        """The app's page: it sets the cookies, and the API calls are its own."""
        await self._browser.goto(LIST_PAGE)
        await self._browser.screenshot("ppip-active")

    async def list_tenders(
        self,
        tab: str,
        since: datetime | None,
        tracked: frozenset[str] = frozenset(),
    ) -> AsyncGenerator[TenderStub]:
        """Active tenders, newest first. `since` is the start of the last successful run.
        Old pages are read too while one of the `tracked` ocids has not been listed (§8.4)."""
        if tab != "active":
            raise ValueError(f"PPIP lists active tenders only, not {tab!r}")
        cutoff = since - OVERLAP if since is not None else None
        drift: list[str] = []
        waiting = set(tracked)
        number = 1
        while True:
            page = await self._page(number)
            drift += [f"page {number}: {place}" for place in page.drift]
            old = cutoff is not None and all(_older(s, cutoff) for s in page.stubs)
            if old and not waiting:
                break
            waiting -= {s.portal_key for s in page.stubs}
            await sync_to_async(self._browser.run.progress)(
                tenders_seen=len(page.stubs)
            )
            for stub in page.stubs:
                yield stub
            if number >= page.last:
                break
            number += 1
        if drift:
            await sync_to_async(alerts.schema_drift)(self._browser.run, drift)

    async def record(self, stub: TenderStub) -> tuple[int, bool]:
        """The tender's row id, and whether it is new."""
        tender_id, created = await sync_to_async(store_tender)(stub)
        if created:
            await sync_to_async(self._browser.run.progress)(tenders_new=1)
        return tender_id, created

    async def fetch_detail(self, stub: TenderStub) -> TenderDetail:
        """Record the tender. PPIP's list already holds its details: no page is opened."""
        return TenderDetail(stub, *await self.record(stub))

    async def fetch_documents(self, detail: TenderDetail) -> list[Document]:
        """Every listed document, each fetched once ever (R8). One that cannot be had is
        logged and counted, and the others still come."""
        documents = []
        for link in detail.stub.files:
            file = PortalFile(
                detail.tender_id, link.portal_doc_id, link.title, link.doc_type
            )
            try:
                documents.append(await self._browser.download(link.url, file))
            except (PageFailed, ValueError) as exc:
                log_event(
                    logger,
                    "document.not_downloaded",
                    level=logging.WARNING,
                    portal=PORTAL,
                    portal_doc_id=link.portal_doc_id,
                    reason=str(exc),
                )
        return documents

    async def _page(self, number: int) -> ActivePage:
        query = {
            "perpage": PER_PAGE,
            "page": number,
            "sortby": "published_at",
            "order": "desc",
        }
        url = f"{ACTIVE_TENDERS}?{urlencode(query)}"
        page = self._browser.page
        await self._browser.visit(
            lambda: page.evaluate(FETCH_JSON_JS, url), expects=ACTIVE_TENDERS
        )
        data = await self._browser.read(ACTIVE_TENDERS)
        bodies = [r.body for r in data.responses if _page_number(r.url) == number]
        if not bodies:
            raise PortalStop(
                StopReason.RESPONSE_SHAPE, f"{ACTIVE_TENDERS}: no JSON answer"
            )
        return parse_active_page(bodies[-1])


def _older(stub: TenderStub, cutoff: datetime) -> bool:
    return stub.published_at is not None and stub.published_at < cutoff


def _page_number(url: str) -> int | None:
    value = parse_qs(urlsplit(url).query).get("page", [""])[0]
    return int(value) if value.isdigit() else None


def active_work(
    since: datetime | None,
    wanted: Wanted | Chooser,
    gate: CategoryGate | None = None,
    pipeline: ledger.Pipeline = ledger.to_processor,
) -> Work:
    """Record what the gate admits. Of what is wanted, the read-once ledger picks the new and
    changed tenders; their files are fetched soonest closing first, and each goes on to the
    `pipeline` as soon as it has them (§8.4). Without a gate only wanted tenders are recorded."""
    choice = chooser(wanted, record_others=gate is not None)

    async def work(browser: PortalBrowser) -> None:
        adapter = PpipAdapter(browser)
        await adapter.open()
        todo: dict[int, TenderDetail] = {}
        verdicts: list[ledger.Verdict] = []

        async def take(stub: TenderStub) -> None:
            detail = await adapter.fetch_detail(stub)
            verdict = await sync_to_async(ledger.check)(detail.tender_id, stub)
            if verdict.needs_documents:
                todo[detail.tender_id] = detail
                verdicts.append(verdict)
            else:
                await sync_to_async(ledger.done)(verdict)

        tracked = await sync_to_async(ledger.tracked)(PORTAL)
        tracked |= await sync_to_async(choice.follow)(PORTAL)
        async for stub in adapter.list_tenders("active", since, tracked):
            admitted = await gate.admit(stub) if gate else stub
            if admitted and await choice.choose(admitted, adapter.record):
                await take(admitted)
        for stub in await choice.late(browser.run):
            await take(stub)
        for verdict in ledger.soonest_first(verdicts):
            await _fetch(adapter, todo[verdict.tender_id], verdict, pipeline)

    return work


async def _fetch(
    adapter: PpipAdapter,
    detail: TenderDetail,
    verdict: ledger.Verdict,
    pipeline: ledger.Pipeline,
) -> None:
    if verdict.needs_documents:
        await adapter.fetch_documents(detail)
    work = await sync_to_async(ledger.done)(verdict)
    if work is not None:
        await sync_to_async(pipeline)(work)


def one_work(key: str, pipeline: ledger.Pipeline = ledger.to_processor) -> Work:
    """Find one tender in the list, and fetch it as a nightly run would."""

    async def work(browser: PortalBrowser) -> None:
        adapter = PpipAdapter(browser)
        await adapter.open()
        listed = adapter.list_tenders("active", timezone.now(), frozenset({key}))
        if stub := await find(listed, key, browser.run):
            detail = await adapter.fetch_detail(stub)
            verdict = await sync_to_async(ledger.check)(detail.tender_id, stub)
            await _fetch(adapter, detail, verdict, pipeline)

    return work


def last_success(portal: str) -> datetime | None:
    """When the newest successful run that recorded new tenders started (§8.5 high-water mark).
    Runs from before the category gate only read the list, so what they saw may never have been
    recorded (ADR 0034)."""
    return (
        CrawlRun.objects.filter(
            portal=portal,
            status=RunStatus.SUCCEEDED,
            mode__in=LISTING_MODES,
            tenders_new__gt=0,
        )
        .order_by("-started_at")
        .values_list("started_at", flat=True)
        .first()
    )


def read_active(  # noqa: PLR0913  (all by name)
    run: PortalRun,
    *,
    wanted: Wanted | None = None,
    pipeline: ledger.Pipeline = ledger.to_processor,
    base_url: str = PPIP_URL,
    store: ObjectStore | None = None,
    sleep: Sleep = asyncio.sleep,
) -> bool:
    """The daily PPIP discovery (§8.1). The classifier chooses, unless `wanted` is given.
    False when a stop condition halted the run."""
    gate = CategoryGate(settings.TENDERSCOUT_CONFIG.keywords, run.row.pk)
    choice = wanted or Classifier(sleep)
    work = active_work(last_success(PORTAL), choice, gate, pipeline)
    return crawl(run, base_url, work, store=store, sleep=sleep)


def read_one(
    run: PortalRun,
    key: str,
    *,
    base_url: str = PPIP_URL,
    store: ObjectStore | None = None,
    sleep: Sleep = asyncio.sleep,
) -> bool:
    """Fetch the tender with this ocid now, for /promote (§9.1)."""
    return crawl(run, base_url, one_work(key), store=store, sleep=sleep)
