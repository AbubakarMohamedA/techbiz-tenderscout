"""Start Chromium for one portal and one run (§6.2.1): one context, its HAR file, nothing that
hides what the bot is (§3.1 R4)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from playwright.async_api import Browser, BrowserContext, Playwright, async_playwright
from playwright.async_api import Error as PlaywrightError

from tenderscout.portals.base import BrowserRefused, BrowserRules

VISIBLE_WINDOW = "--ozone-platform=x11"  # a real X window, on Xvfb on the server


@asynccontextmanager
async def browser_context(
    rules: BrowserRules, har: Path
) -> AsyncIterator[BrowserContext]:
    """The run's only browser context. The HAR file is written when it closes."""
    async with async_playwright() as playwright:
        browser = await _launch(playwright, rules)
        try:
            context = await _context(browser, rules, har)
            try:
                yield context
            finally:
                with suppress(PlaywrightError):  # the browser may have crashed
                    await context.close()
        finally:
            await browser.close()


async def _launch(playwright: Playwright, rules: BrowserRules) -> Browser:
    """Chromium as it comes: no proxy, plugins or flags that hide it. A visible browser gets one
    flag: without it, Chromium with no display starts anyway with no window (ADR 0030)."""
    args = [] if rules.headless else [VISIBLE_WINDOW]
    try:
        return await playwright.chromium.launch(headless=rules.headless, args=args)
    except PlaywrightError as exc:
        if "xserver" in str(exc).lower() or "$DISPLAY" in str(exc):
            raise BrowserRefused(
                f"{rules.portal} needs a visible window and there is no display: "
                "start the crawl worker under Xvfb (xvfb-run)"
            ) from exc
        raise BrowserRefused(
            "Chromium did not start; install it with: playwright install chromium"
        ) from exc


async def _context(browser: Browser, rules: BrowserRules, har: Path) -> BrowserContext:
    page = await browser.new_page()
    user_agent = str(await page.evaluate("navigator.userAgent"))
    await page.close()
    rules.check_user_agent(user_agent)
    suffix = rules.user_agent_suffix
    return await browser.new_context(
        accept_downloads=True,
        locale="en-KE",
        timezone_id="Africa/Nairobi",
        viewport={"width": 1366, "height": 768},
        user_agent=f"{user_agent} {suffix}" if suffix else None,
        record_har_path=har,
    )
