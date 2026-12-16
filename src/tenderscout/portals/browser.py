"""PortalBrowser: every page and download of a portal goes through it (§6.2.1).

It waits before each page (R1), retries with back-off and counts errors (R7), stops on a stop
condition (R4), and keeps the books: run counters, audit log, screenshots. Adapters use `page` to
find things, and go anywhere only with goto, click, visit and download (ADR 0030).
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from asgiref.sync import sync_to_async
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Locator, Page

from common import storage_keys
from common.logging import log_event
from common.storage import ObjectStore, StorageError
from tenderscout import audit
from tenderscout.db.models import Document
from tenderscout.portals import downloads
from tenderscout.portals.base import (
    BACK_OFF_S,
    BAD_REQUEST,
    CAPTCHA_SELECTOR,
    MAX_ERRORS_IN_A_ROW,
    CircuitOpen,
    Pacer,
    PageFailed,
    Sleep,
    StopReason,
    check_typed_address,
    http_error,
)
from tenderscout.portals.downloads import PortalFile
from tenderscout.portals.fetch import fetch
from tenderscout.portals.network import ApiResponse, Traffic
from tenderscout.scheduling.runs import PortalRun

# One page or file, all of it. With the longest back-off it stays within the run lock's TTL.
ATTEMPT_S = 10 * 60
Paths = tuple[str, ...]

logger = logging.getLogger("tenderscout.portals")


@dataclass(frozen=True)
class PageData:
    """What a page gave: its JSON answers, or its HTML when there were none."""

    responses: tuple[ApiResponse, ...]
    html: str | None


@dataclass(frozen=True)
class Tools:
    """What a PortalBrowser works with, made by `engine.crawl`."""

    run: PortalRun
    traffic: Traffic
    pacer: Pacer
    store: ObjectStore
    base_url: str
    folder: Path
    sleep: Sleep


class PortalBrowser:
    """One portal, one page at a time."""

    def __init__(self, page: Page, tools: Tools) -> None:
        self.page = page
        self._tools = tools
        self._run = tools.run
        self._traffic = tools.traffic
        self._turn = asyncio.Lock()  # R1: never two pages at once
        self._errors_in_a_row = 0
        self._photographed: set[str] = set()

    @property
    def run(self) -> PortalRun:
        """The run this browser works for: adapters add their counters to it."""
        return self._run

    # --- pages -------------------------------------------------------------------------------
    async def goto(self, address: str, *, expects: str | Paths | None = None) -> None:
        """Open an address of the portal. e-GP's inner pages are reached with click only."""
        url = self._own(address)
        check_typed_address(url)
        await self.visit(lambda: self.page.goto(url), expects=expects)

    async def click(self, target: Locator, *, expects: str | None = None) -> None:
        """Follow a link or button. If the page it led to failed, that page is reloaded."""
        before = self.page.url

        async def follow() -> None:
            if self.page.url != before:
                await self.page.reload()
                return
            await target.scroll_into_view_if_needed()
            await target.click()

        await self.visit(follow, expects=expects)

    async def visit(
        self,
        action: Callable[[], Awaitable[object]],
        *,
        expects: str | Paths | None = None,
    ) -> None:
        """Do anything that loads a page or data, as one paced and retried visit. `expects` is
        the path of the API call the page needs, or several: if one fails, the page failed."""
        needed = (expects,) if isinstance(expects, str) else expects or ()

        async def attempt() -> None:
            await action()
            await self.page.wait_for_load_state("load")
            await self._traffic.quiet()
            await self._look_for_stops()
            status = self._traffic.document_status
            if status is not None and status >= BAD_REQUEST:
                raise http_error(status, self.page.url)
            for path in needed:
                self._traffic.expect(path)

        async with self._turn:
            await self._retrying(attempt)
            await sync_to_async(self._record_page)(self.page.url)

    async def read(self, path: str) -> PageData:
        """The JSON this page loaded from `path`, or the page's HTML when there was none."""
        found = self._traffic.captured(path)
        if found:
            return PageData(found, None)
        log_event(logger, "page.dom_fallback", portal=self._run.row.portal, route=path)
        return PageData((), await self.page.content())

    async def screenshot(self, name: str) -> None:
        """Keep a picture of the page, once per name and run (the first page of each list)."""
        if name in self._photographed:
            return
        self._photographed.add(name)
        key = storage_keys.run_file(self._run.row.pk, f"{name}.png")
        try:
            data = await self.page.screenshot()
            await sync_to_async(self._tools.store.put)(key, data, "image/png")
        except (PlaywrightError, StorageError) as exc:  # an aid, not worth the run
            log_event(logger, "screenshot.failed", level=logging.WARNING, exc=exc)

    # --- files -------------------------------------------------------------------------------
    async def download(self, target: Locator | str, file: PortalFile) -> Document:
        """Save the file behind a link to click, or at an address of the portal. A file the bot
        already has is not asked for again (R8)."""
        if isinstance(target, str):
            target = self._own(target)
        async with self._turn:
            portal = self._run.row.portal
            document = await sync_to_async(downloads.known)(portal, file)
            if document is not None:
                return document
            fetched = await self._retrying(
                lambda: fetch(self.page, self._traffic, target, self._tools.folder)
            )
            document = await sync_to_async(downloads.keep)(
                self._tools.store, portal, file, fetched
            )
            await sync_to_async(self._run.progress)(docs_downloaded=1)
            return document

    async def save_page(self, file: PortalFile) -> Document:
        """The page as it is now, as a PDF for the record. Opens nothing."""
        portal = self._run.row.portal
        document = await sync_to_async(downloads.known)(portal, file)
        if document is not None:
            return document
        try:
            data = await self.page.pdf(format="A4", print_background=True)
        except PlaywrightError as exc:
            raise PageFailed("the page could not be saved as PDF") from exc
        return await sync_to_async(downloads.keep_page)(
            self._tools.store, portal, file, data, self.page.url
        )

    # --- rules -------------------------------------------------------------------------------
    async def _retrying[T](self, attempt: Callable[[], Awaitable[T]]) -> T:
        """R1, R4 and R7 around one page or file."""
        for back_off_s in (*BACK_OFF_S, None):
            self._traffic.check()
            await self._tools.pacer.wait()
            self._traffic.begin()
            try:
                async with asyncio.timeout(ATTEMPT_S):
                    result = await attempt()
                self._traffic.check()
            except (PageFailed, PlaywrightError, TimeoutError) as exc:
                failure = await self._failed(exc)
                if back_off_s is None or not failure.retry:
                    raise failure from exc
                await self._tools.sleep(back_off_s)
            else:
                self._errors_in_a_row = 0
                return result
        raise AssertionError("the last attempt returns or raises")

    async def _failed(self, exc: Exception) -> PageFailed:
        """Count an error. A stop condition behind it comes first: that is never retried."""
        try:
            await self._look_for_stops()
        except PlaywrightError:
            pass  # the page is gone or still changing
        failure = exc if isinstance(exc, PageFailed) else PageFailed(type(exc).__name__)
        if self.page.is_closed():
            failure = PageFailed("the browser page was closed", retry=False)
        self._errors_in_a_row += 1
        await sync_to_async(self._run.progress)(errors=1)
        log_event(
            logger,
            "page.failed",
            level=logging.WARNING,
            portal=self._run.row.portal,
            reason=str(failure),
        )
        if self._errors_in_a_row >= MAX_ERRORS_IN_A_ROW:
            raise CircuitOpen(f"{MAX_ERRORS_IN_A_ROW} errors in a row") from exc
        return failure

    async def _look_for_stops(self) -> None:
        self._traffic.check_login(self.page.url)
        captcha = self.page.locator(CAPTCHA_SELECTOR).filter(visible=True)
        if await captcha.count():
            path = urlsplit(self.page.url).path
            self._traffic.halt(StopReason.CAPTCHA, f"on {path}")
            self._traffic.check()

    def _own(self, address: str) -> str:
        base_url = self._tools.base_url
        url = urljoin(base_url, address)
        if urlsplit(url)[:2] != urlsplit(base_url)[:2]:
            raise ValueError("the address is on another site than the portal")
        return url

    def _record_page(self, url: str) -> None:
        row = self._run.row
        self._run.progress(pages_visited=1)
        audit.record(
            audit.Action.CRAWL,
            actor=audit.SYSTEM,
            entity="page",
            entity_id=url,
            details={"portal": row.portal, "run_id": row.pk},
        )
