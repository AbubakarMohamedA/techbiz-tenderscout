"""The access rules every portal is read by (§3.1, §3.1.1): who may run headless, the pace between
pages, the stop conditions and the errors. The engine applies them; no adapter can loosen them."""

from __future__ import annotations

import random
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Self
from urllib.parse import urlsplit

from common.config_types import CrawlConfig
from tenderscout.db.choices import PORTALS

MIN_DELAY_S = 3  # R1: at most one page every 3-8 s
BACK_OFF_S = (30, 120, 600)  # R7, so at most 3 retries per page
MAX_ERRORS_IN_A_ROW = 10  # R7, the circuit breaker
BAD_REQUEST = 400
SERVER_ERROR = 500

Sleep = Callable[[float], Awaitable[None]]

_LOGIN_PATH = re.compile(r"(^|/)(log-?in|sign-?in|sso)([/?.]|$)", re.IGNORECASE)
_LOGIN_HOSTS = ("login", "sso", "accounts")
# e-GP's pages whose address holds a hash made by the portal (§4.2.2).
_HASH_ROUTE = re.compile(r"/before-(view-tender-notice|tender-opening-report)/")
# A CAPTCHA a visitor would see. An invisible reCAPTCHA shows only a badge and asks nothing.
CAPTCHA_SELECTOR = ", ".join(
    (
        '.g-recaptcha:not([data-size="invisible"])',
        ".h-captcha",
        ".cf-turnstile",
        'iframe[src*="captcha" i]:not([src*="size=invisible"])',
        'iframe[src*="challenges.cloudflare.com"]',
        'img[src*="captcha" i]',
        'input[name*="captcha" i]',
    )
)


class StopReason(StrEnum):
    BLOCKED = "BLOCKED"
    CAPTCHA = "CAPTCHA"
    LOGIN_WALL = "LOGIN_WALL"
    RESPONSE_SHAPE = "RESPONSE_SHAPE"  # raised by the adapters, which know the shape


class PortalStop(Exception):
    """A stop condition (R4): the portal is left alone for the rest of the run. `detail` is
    stored and sent to people, so it never holds text of the page."""

    def __init__(self, reason: StopReason, detail: str) -> None:
        super().__init__(f"{reason}: {detail}")
        self.reason = reason


class PageFailed(Exception):
    """A page or file could not be read, after the retries if a retry could help."""

    def __init__(self, message: str, *, retry: bool = True) -> None:
        super().__init__(message)
        self.retry = retry


class CircuitOpen(Exception):
    """Too many errors in a row (R7): the run ends as FAILED."""


class BrowserRefused(RuntimeError):
    """No browser that keeps to the portal's conditions can be started."""


@dataclass(frozen=True)
class BrowserRules:
    """How Chromium may run for a portal. e-GP allowed the bot on condition that it uses a
    visible window and the stock user agent (§3.1.1), so nothing else can be built for it."""

    portal: str
    headless: bool
    user_agent_suffix: str = ""

    def __post_init__(self) -> None:
        if self.portal not in PORTALS:
            raise ValueError(f"unknown portal {self.portal!r}")
        if self.portal == "EGP" and self.headless:
            raise BrowserRefused("e-GP must never be read with a headless browser")
        if self.portal == "EGP" and self.user_agent_suffix:
            raise BrowserRefused("e-GP is read with the stock user agent, no suffix")

    @classmethod
    def from_settings(cls, portal: str, config: CrawlConfig) -> Self:
        """HEADLESS and CRAWL_USER_AGENT_SUFFIX apply to PPIP only (Appendix B)."""
        if portal == "EGP":
            return cls(portal, headless=False)
        return cls(portal, config.headless, config.user_agent_suffix)

    def check_user_agent(self, user_agent: str) -> None:
        """What the running browser says of itself, whatever it was asked to be."""
        if not self.headless and "headless" in user_agent.lower():
            raise BrowserRefused(f"{self.portal}: Chromium started headless")


class Pacer:
    """The random wait before every page and download (R1)."""

    def __init__(self, min_s: float, max_s: float, sleep: Sleep) -> None:
        if not MIN_DELAY_S <= min_s <= max_s:
            raise ValueError(f"the wait between pages is at least {MIN_DELAY_S} s")
        self._range = (min_s, max_s)
        self._sleep = sleep
        self._random = random.SystemRandom()

    async def wait(self) -> None:
        await self._sleep(self._random.uniform(*self._range))


def login_page(url: str) -> str | None:
    """The path of a login page, also of a route inside an app (`#/login`); else None."""
    parts = urlsplit(url)
    if (parts.hostname or "").split(".")[0] in _LOGIN_HOSTS:
        return parts.path or "/"
    return next(
        (p for p in (parts.path, parts.fragment) if _LOGIN_PATH.search(p)), None
    )


def check_typed_address(url: str) -> None:
    """Refuse an address no person could type."""
    if _HASH_ROUTE.search(urlsplit(url).path):
        raise ValueError("this page is reached with a click only")


def http_error(status: int, url: str) -> PageFailed:
    """Only a server error can be gone a moment later."""
    path = urlsplit(url).path
    return PageFailed(f"HTTP {status} from {path}", retry=status >= SERVER_ERROR)
