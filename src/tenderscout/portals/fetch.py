"""Getting a file through the browser (§6.2.1): from a link to click, as e-GP needs, or from an
address of the portal, as PPIP gives. Either way the portal sees a normal browser download."""

from __future__ import annotations

import asyncio
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import unquote, urlsplit

from playwright.async_api import Download, Locator, Page

from tenderscout.portals.base import BAD_REQUEST, PageFailed, http_error
from tenderscout.portals.downloads import Fetched
from tenderscout.portals.network import Traffic

DOWNLOAD_START_S = 60

# Fetched by the page first, so a refusal can be seen: a plain download link hides the status.
FETCH_FILE_JS = """async ([url, name]) => {
  const answer = await fetch(url);
  if (answer.ok) {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(await answer.blob());
    link.download = name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
  }
  return [answer.status, answer.url];
}"""


async def fetch(
    page: Page, traffic: Traffic, target: Locator | str, folder: Path
) -> Fetched:
    """One try. `target` is a link or button, or the full address of a file of the portal."""
    started: asyncio.Future[Download] = asyncio.get_running_loop().create_future()

    def on_download(download: Download) -> None:
        if not started.done():
            started.set_result(download)

    page.on("download", on_download)
    try:
        if isinstance(target, str):
            await _from_address(page, traffic, target)
        else:
            await target.scroll_into_view_if_needed()
            await target.click()
        download = await _first(traffic, started)
    finally:
        page.remove_listener("download", on_download)
    path = folder / "download"
    await download.save_as(path)
    data = path.read_bytes()
    path.unlink()
    if not data:
        raise PageFailed("the downloaded file is empty")
    if isinstance(target, str):
        url = target
    else:
        url = download.url if download.url.startswith("http") else page.url
    return Fetched(data, download.suggested_filename, url)


async def _from_address(page: Page, traffic: Traffic, url: str) -> None:
    name = unquote(PurePosixPath(urlsplit(url).path).name)
    status, final_url = await page.evaluate(FETCH_FILE_JS, [url, name])
    traffic.judge(status, urlsplit(url).path)
    traffic.check_login(final_url)
    if status >= BAD_REQUEST:
        raise http_error(status, url)


async def _first(traffic: Traffic, started: asyncio.Future[Download]) -> Download:
    """The download, unless the portal refuses it or nothing comes."""
    refused = asyncio.ensure_future(traffic.stopped.wait())
    either: set[asyncio.Future[Any]] = {started, refused}
    try:
        await asyncio.wait(
            either, timeout=DOWNLOAD_START_S, return_when=asyncio.FIRST_COMPLETED
        )
    finally:
        refused.cancel()
    traffic.check()
    if not started.done():
        raise PageFailed("no file came from the download link")
    return started.result()
