"""What the nightly runs with the classifier have in common, on both portals: the run's sleep, in which
the fake LLM worker answers, and one portal on the test's site."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import Any

import pytest
from asgiref.sync import sync_to_async

from tenderscout.classify.night import POLL_S
from tenderscout.db.models import AuditLog, CrawlRun
from tenderscout.llm import runner
from tenderscout.portals.egp import adapter as egp_adapter
from tenderscout.portals.ppip import adapter as ppip_adapter
from tenderscout.scheduling.runs import PortalRun
from tests.classify.claude import answer
from tests.portals.conftest import Clock, Crawler
from tests.portals.site import Site

YES = answer(True, 0.9, "ERP")


@pytest.fixture(autouse=True)
def a_little_real_pace(clock: Clock) -> None:
    clock.real_s = 0.12


class Waiting:
    """The run's own sleep. While it waits for Claude, the LLM worker does its job."""

    def __init__(self, clock: Clock) -> None:
        self.clock = clock
        self.polls = 0
        self.worker_runs = True

    async def sleep(self, seconds: float) -> None:
        if seconds != POLL_S:
            await self.clock.sleep(seconds)
            return
        self.polls += 1
        if self.worker_runs:
            await sync_to_async(runner.drain)()


@pytest.fixture
def waiting(clock: Clock) -> Waiting:
    return Waiting(clock)


@pytest.fixture
def only(
    monkeypatch: pytest.MonkeyPatch, crawler: Crawler, site: Site, waiting: Waiting
) -> Callable[[str], None]:
    """The main run and /promote read one portal, on the test's site; the other one is empty."""

    def nothing(run: PortalRun, *_args: Any, **_options: Any) -> bool:
        return True

    def choose(portal: str) -> None:
        for name, module in (("PPIP", ppip_adapter), ("EGP", egp_adapter)):
            for function in ("read_active", "read_one"):
                read = partial(
                    getattr(module, function),
                    base_url=site.url,
                    store=crawler.store,
                    sleep=waiting.sleep,
                )
                monkeypatch.setattr(
                    module, function, read if name == portal else nothing
                )

    return choose


def last_run() -> CrawlRun:
    return CrawlRun.objects.latest("id")


def sends_marked() -> int:
    return AuditLog.objects.filter(entity="document", details__outcome="SENT").count()
