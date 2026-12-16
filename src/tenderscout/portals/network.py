"""What the browser sends and receives (§6.2.1): the JSON of the portal's own `/api/` calls is kept
for the parsers, and a refusal by the portal stops the run."""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from urllib.parse import urlsplit

from playwright.async_api import BrowserContext, Request, Response
from playwright.async_api import Error as PlaywrightError

from common.logging import log_event
from tenderscout.portals.base import (
    SERVER_ERROR,
    PageFailed,
    PortalStop,
    StopReason,
    login_page,
)

API_PREFIX = "/api/"
QUIET_S = 0.5  # a page is ready when nothing was loading for this long
QUIET_TIMEOUT_S = 30  # some pages never go quiet: read them as they are
BODY_TIMEOUT_S = 30

TOO_MANY = 429
FORBIDDEN = 403
UNAUTHORISED = 401
# A refused picture or font is not a block of the bot.
PASSIVE = ("image", "font", "stylesheet", "media", "manifest")

logger = logging.getLogger("tenderscout.portals")


@dataclass(frozen=True)
class ApiResponse:
    url: str
    method: str
    status: int
    body: object  # parsed JSON, unchecked: the parser validates its shape
    sent: str | None = None  # the request's body: e-GP names the list page only there

    @property
    def path(self) -> str:
        return urlsplit(self.url).path


class Traffic:
    """Follows every request of one browser context. `begin()` starts a new page."""

    def __init__(self, context: BrowserContext, host: str) -> None:
        self._host = host
        self.stopped = asyncio.Event()
        self._stop: PortalStop | None = None
        self.begin()
        context.on("request", self._on_request)
        context.on("requestfinished", self._on_done)
        context.on("requestfailed", self._on_done)
        context.on("response", self._on_response)

    def begin(self) -> None:
        self.document_status: int | None = None
        self._open: set[Request] = set()
        self._last_activity = asyncio.get_running_loop().time()
        self._captured: list[ApiResponse] = []
        self._failed: list[tuple[str, int]] = []
        self._bodies: set[asyncio.Task[None]] = set()

    # --- stop conditions ---------------------------------------------------------------------
    def halt(self, reason: StopReason, detail: str) -> None:
        """Remember the first stop condition; nothing can take it back."""
        if self._stop is None:
            self._stop = PortalStop(reason, detail)
            self.stopped.set()

    def check(self) -> None:
        if self._stop is not None:
            raise self._stop

    def judge(self, status: int, path: str) -> None:
        if status in (FORBIDDEN, TOO_MANY):
            self.halt(StopReason.BLOCKED, f"HTTP {status} from {path}")

    def check_login(self, url: str) -> None:
        """Stop when the browser was sent to a login page, then raise any stop."""
        path = login_page(url)
        if path is not None:
            self.halt(StopReason.LOGIN_WALL, path)
        self.check()

    # --- capture -----------------------------------------------------------------------------
    def captured(self, path: str) -> tuple[ApiResponse, ...]:
        """The JSON answers of this page whose path starts with `path`."""
        return tuple(r for r in self._captured if r.path.startswith(path))

    def expect(self, path: str) -> None:
        """Raise when the call the page needs failed. No call at all is for the DOM fallback."""
        if self.captured(path):
            return
        for failed_path, status in self._failed:
            if failed_path.startswith(path):
                raise PageFailed(f"HTTP {status} from {failed_path}")

    async def quiet(self) -> None:
        """Wait until the page stopped loading. Playwright's `networkidle` fires once per
        document, so it says nothing after a click inside a single-page app."""
        now = asyncio.get_running_loop().time
        self._last_activity = now()
        deadline = now() + QUIET_TIMEOUT_S
        while not self.stopped.is_set():
            if not self._open and now() - self._last_activity >= QUIET_S:
                break
            if now() >= deadline:
                log_event(logger, "page.never_quiet", level=logging.WARNING)
                break
            await asyncio.sleep(0.05)
        if self._bodies:
            _, late = await asyncio.wait(self._bodies, timeout=BODY_TIMEOUT_S)
            for task in late:
                task.cancel()

    # --- events ------------------------------------------------------------------------------
    def _on_request(self, request: Request) -> None:
        self._open.add(request)
        self._last_activity = asyncio.get_running_loop().time()

    def _on_done(self, request: Request) -> None:
        self._open.discard(request)
        self._last_activity = asyncio.get_running_loop().time()

    def _on_response(self, response: Response) -> None:
        request, parts = response.request, urlsplit(response.url)
        host = parts.hostname or ""
        if host != self._host and not host.endswith(f".{self._host}"):
            return
        if response.status == TOO_MANY or request.resource_type not in PASSIVE:
            self.judge(response.status, parts.path)
        if _is_main_document(request):
            self.document_status = response.status
            if response.status == UNAUTHORISED:
                self.halt(StopReason.LOGIN_WALL, f"HTTP 401 from {parts.path}")
        if not parts.path.startswith(API_PREFIX):
            return
        if response.ok:
            task = asyncio.create_task(self._keep(response, self._captured))
            self._bodies.add(task)
        elif response.status >= SERVER_ERROR:
            self._failed.append((parts.path, response.status))

    @staticmethod
    async def _keep(response: Response, page: list[ApiResponse]) -> None:
        """Into the list of the page that asked, even if the answer comes after it."""
        try:
            body = json.loads(await response.body())
        except PlaywrightError, ValueError:  # gone with its page, or not JSON
            log_event(
                logger,
                "response.not_captured",
                level=logging.WARNING,
                route=urlsplit(response.url).path,
            )
            return
        asked = response.request
        page.append(
            ApiResponse(
                response.url, asked.method, response.status, body, asked.post_data
            )
        )


def _is_main_document(request: Request) -> bool:
    if not request.is_navigation_request():
        return False
    try:
        return request.frame.parent_frame is None
    except PlaywrightError:  # a new window that has no page yet
        return True
