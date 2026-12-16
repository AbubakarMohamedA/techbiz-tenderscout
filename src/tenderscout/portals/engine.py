"""The browser engine (§6.2.1): one Chromium context for one portal and one run.

    with portal_run("PPIP", RunMode.MAIN) as run:
        crawl(run, "https://tenders.go.ke", read_everything)

    async def read_everything(browser: PortalBrowser) -> None:
        await browser.goto("/tenders", expects="/api/active-tenders")
        data = await browser.read("/api/active-tenders")

A stop condition ends the run as HALTED and alerts the owner (R4); the HAR file of the run is
kept whatever happens. See tenderscout.portals.browser for what the work can do, and ADR 0030.
"""

from __future__ import annotations

import asyncio
import logging
import tempfile
from collections.abc import Awaitable, Callable
from pathlib import Path
from urllib.parse import urlsplit

from asgiref.sync import async_to_sync, sync_to_async
from django.conf import settings

from common import storage_keys
from common.logging import log_event
from common.storage import ObjectStore, StorageError, object_store_from_settings
from tenderscout.portals.alerts import halt
from tenderscout.portals.base import (
    BrowserRefused,
    BrowserRules,
    Pacer,
    PortalStop,
    Sleep,
)
from tenderscout.portals.browser import PortalBrowser, Tools
from tenderscout.portals.launch import browser_context
from tenderscout.portals.network import Traffic
from tenderscout.scheduling.runs import PortalRun

Work = Callable[[PortalBrowser], Awaitable[None]]
LOOPBACK = ("127.0.0.1", "localhost", "::1")

logger = logging.getLogger("tenderscout.portals")


def crawl(
    run: PortalRun,
    base_url: str,
    work: Work,
    *,
    store: ObjectStore | None = None,
    sleep: Sleep = asyncio.sleep,
) -> bool:
    """Do the work in the portal's browser, inside a `portal_run` block. False means a stop
    condition ended the run as HALTED; other errors are raised and make it FAILED."""
    host = urlsplit(base_url).hostname or ""
    if settings.PORTALS_LOOPBACK_ONLY and host not in LOOPBACK:
        raise BrowserRefused(f"these settings open no portal, only {LOOPBACK[0]}")
    try:
        # async_to_sync keeps database calls on this thread and its connection.
        async_to_sync(_crawl)(
            run, base_url, work, store or object_store_from_settings(), sleep
        )
    except PortalStop as stop:
        halt(run, stop)
        return False
    return True


async def _crawl(
    run: PortalRun, base_url: str, work: Work, store: ObjectStore, sleep: Sleep
) -> None:
    config = settings.TENDERSCOUT_ENV.crawl
    rules = BrowserRules.from_settings(run.row.portal, config)
    pacer = Pacer(config.min_delay_s, config.max_delay_s, sleep)
    with tempfile.TemporaryDirectory(prefix="tenderscout-") as name:
        folder = Path(name)
        har = folder / "har.zip"
        try:
            async with browser_context(rules, har) as context:
                traffic = Traffic(context, urlsplit(base_url).hostname or "")
                tools = Tools(run, traffic, pacer, store, base_url, folder, sleep)
                browser = PortalBrowser(await context.new_page(), tools)
                try:
                    await work(browser)
                    traffic.check()  # even if the work swallowed the stop
                except Exception:
                    await browser.screenshot("last")
                    raise
        finally:
            await sync_to_async(_keep_har)(run, store, har)


def _keep_har(run: PortalRun, store: ObjectStore, har: Path) -> None:
    """For audit and debugging; holds cookies, so it goes to the encrypted storage only."""
    if not har.exists():
        return
    key = storage_keys.run_file(run.row.pk, har.name)
    try:
        store.put(key, har.read_bytes(), "application/zip")
    except StorageError as exc:
        log_event(logger, "har.not_stored", level=logging.ERROR, exc=exc)
        return
    run.row.har_storage_key = key
    run.row.save(update_fields=["har_storage_key"])
