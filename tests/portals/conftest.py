"""The browser engine runs for real in these tests (Chromium, Redis, PostgreSQL) against a site on
127.0.0.1. Only the waiting between pages is faked: `clock.waits` holds what was asked for."""

from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
from collections.abc import Callable, Iterator
from dataclasses import replace
from typing import Any

import pytest
from playwright.async_api import Page
from redis import Redis
from types_boto3_s3 import S3Client

from common.storage import ObjectStore
from tenderscout.db.models import CrawlRun
from tenderscout.portals.egp.adapter import active_work
from tenderscout.portals.engine import Work, crawl
from tenderscout.scheduling.runs import RunMode, portal_run
from tests.portals.egp_site import EgpSite
from tests.portals.site import Site, running_site
from tests.scheduling.conftest import redis_client
from tests.storage.conftest import s3, storage_config

__all__ = ["redis_client", "s3"]


class Clock:
    """Stands in for asyncio.sleep between pages. `real_s` makes each wait take that long:
    Chromium refuses more than about ten downloads a second, which the real 3-8 s pace never
    comes near (ADR 0031)."""

    def __init__(self) -> None:
        self.waits: list[float] = []
        self.real_s = 0.0

    async def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)
        if self.real_s:
            await asyncio.sleep(self.real_s)

    @property
    def pacing(self) -> list[float]:
        return [w for w in self.waits if w < 30]

    @property
    def back_off(self) -> list[float]:
        return [w for w in self.waits if w >= 30]


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def site() -> Iterator[Site]:
    with running_site() as running:
        yield running


class Crawler:
    """Runs work in the engine as a Celery task would, and returns the run's record."""

    def __init__(self, site: Site, clock: Clock) -> None:
        self._site = site
        self._clock = clock
        self.store = ObjectStore(storage_config())

    def __call__(
        self, work: Work, portal: str = "PPIP", base_url: str | None = None
    ) -> CrawlRun:
        url = base_url or self._site.url
        with portal_run(portal, RunMode.MAIN) as run:
            crawl(run, url, work, store=self.store, sleep=self._clock.sleep)
        return CrawlRun.objects.get(pk=run.row.pk)


@pytest.fixture
def crawler(
    db: None, redis_client: Redis, s3: S3Client, site: Site, clock: Clock
) -> Crawler:
    return Crawler(site, clock)


def use_crawl_settings(settings: Any, **changes: Any) -> None:
    """Change settings.TENDERSCOUT_ENV.crawl for one test."""
    env = settings.TENDERSCOUT_ENV
    settings.TENDERSCOUT_ENV = replace(env, crawl=replace(env.crawl, **changes))


# --- a visible window, for e-GP ------------------------------------------------------------------
@pytest.fixture
def no_desktop(monkeypatch: pytest.MonkeyPatch) -> None:
    """Never open a window on the developer's own screen."""
    for name in ("DISPLAY", "WAYLAND_DISPLAY", "XDG_SESSION_TYPE"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def virtual_display(
    no_desktop: None, monkeypatch: pytest.MonkeyPatch
) -> Iterator[None]:
    program = shutil.which("Xvfb")
    if program is None:
        pytest.fail("Headed tests need Xvfb: install the xvfb package")
    read_end, write_end = os.pipe()
    command = [program, "-displayfd", str(write_end), "-screen", "0", "1400x900x24"]
    server = subprocess.Popen(  # noqa: S603 - fixed program and arguments
        command,
        pass_fds=[write_end],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    os.close(write_end)
    try:
        with os.fdopen(read_end) as reader:
            number = reader.readline().strip()
        assert number, "Xvfb did not start"
        monkeypatch.setenv("DISPLAY", f":{number}")
        yield
    finally:
        server.terminate()
        server.wait(timeout=10)


# --- e-GP ---------------------------------------------------------------------------------------
@pytest.fixture
def egp(site: Site) -> EgpSite:
    return EgpSite(site)


@pytest.fixture(name="run")
def run_egp(crawler: Crawler) -> Callable[..., CrawlRun]:
    def start(*wanted: int) -> CrawlRun:
        keys = {str(i) for i in wanted}
        return crawler(active_work(lambda s: s.portal_key in keys), portal="EGP")

    return start


@pytest.fixture
def addresses(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    """Every address the bot itself opened, as opposed to clicked."""
    opened: list[str] = []
    goto = Page.goto

    async def spy(self: Page, url: str, **options: Any) -> Any:
        opened.append(url)
        return await goto(self, url, **options)

    monkeypatch.setattr(Page, "goto", spy)
    yield opened
