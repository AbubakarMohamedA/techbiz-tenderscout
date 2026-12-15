"""The browser engine runs for real in these tests (Chromium, Redis, PostgreSQL) against a site on
127.0.0.1. Only the waiting between pages is faked: `clock.waits` holds what was asked for."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from dataclasses import replace
from typing import Any

import pytest
from redis import Redis
from types_boto3_s3 import S3Client

from common.storage import ObjectStore
from tenderscout.db.models import CrawlRun
from tenderscout.portals.engine import Work, crawl
from tenderscout.scheduling.runs import RunMode, portal_run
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
