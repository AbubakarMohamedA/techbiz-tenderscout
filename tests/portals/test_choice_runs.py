"""The nightly run with the classifier on PPIP: software tenders are recorded, downloaded, and each
stored document goes to the processor exactly once. Real Chromium, pages from 127.0.0.1; the fake
Claude answers while the run waits. e-GP: test_choice_runs_egp.py."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

import pytest
from redis import Redis

from tenderscout.classify import possible_tenders, promote
from tenderscout.classify.night import POLL_S
from tenderscout.db.models import CrawlRun, Document, ProcessingLedger, Tender
from tenderscout.portals.ppip import adapter as ppip_adapter
from tenderscout.scheduling.locks import PortalLock
from tenderscout.tasks import crawl
from tests.classify.claude import answer, answers_by_title
from tests.classify.conftest import claude_on
from tests.documents.queued import sent_documents
from tests.llm.conftest import LlmEnv
from tests.llm.fake_client import FakeClaude
from tests.portals.choice import (
    YES,
    Waiting,
    a_little_real_pace,
    last_run,
    only,
    waiting,
)
from tests.portals.ppip_data import page_of, tender
from tests.portals.site import Answer, Site, as_json, html

__all__ = ["a_little_real_pace", "claude_on", "only", "waiting"]
pytestmark = pytest.mark.fr("FR-017")
LATER = "2099-01-10 10:00:00"


# --- PPIP ---------------------------------------------------------------------------------------
def listed(number: int, title: str, **changes: Any) -> dict[str, Any]:
    record = tender() | {
        "id": number,
        "ocid": f"ocds-{number}",
        "title": title,
        "tender_ref": f"X/{number}/2026",
        "close_at": LATER,
    }
    record["documents"] = [
        record["documents"][0] | {"id": number, "url": f"/storage/{number}.pdf"}
    ]
    return record | changes


class Ppip:
    def __init__(self, site: Site) -> None:
        self.site = site
        site.serve("/tenders", html("<div id=app></div>"))

    def lists(self, *records: dict[str, Any]) -> None:
        self.pages(list(records))

    def pages(self, *pages: list[dict[str, Any]]) -> None:
        bodies = [page_of(p, n, last=len(pages)) for n, p in enumerate(pages, 1)]
        self.site.serve(ppip_adapter.ACTIVE_TENDERS, *map(as_json, bodies))
        for record in (r for page in pages for r in page):
            for path in (d["url"] for d in record["documents"]):
                data = b"%PDF-1.7 " + path.encode()
                self.site.serve(path, Answer(data, 200, "application/pdf"))

    @property
    def fetched(self) -> list[str]:
        return [p for p in self.site.hits if p.startswith("/storage/")]


@pytest.fixture
def ppip(site: Site, only: Callable[[str], None], claude_on: LlmEnv) -> Ppip:
    only("PPIP")
    return Ppip(site)


def test_software_tenders_are_downloaded_and_each_document_is_processed_once(
    ppip: Ppip, fake_llm: FakeClaude, redis_client: Redis, waiting: Waiting
) -> None:
    answers_by_title(
        fake_llm, {"Payroll system": YES, "Metering system": answer(True, 0.5)}
    )
    ppip.lists(
        listed(1, "Payroll system"),
        listed(2, "Metering system"),
        listed(3, "PA system"),
        listed(4, "Vehicle tyres"),
    )

    crawl.main_run.apply(throw=True)

    assert last_run().status == "SUCCEEDED"
    assert Tender.objects.count() == 4
    assert ppip.fetched == ["/storage/1.pdf"]
    document = Document.objects.get()
    assert document.tender is not None
    assert document.tender.title == "Payroll system"
    assert sent_documents(redis_client) == [document.pk]
    assert ProcessingLedger.objects.get().pk == document.tender_id
    assert waiting.polls == 1
    assert len(fake_llm.calls) == 3  # never asked about the tyres

    crawl.main_run.apply(throw=True)  # the next night: nothing changed

    assert ppip.fetched == ["/storage/1.pdf"]
    assert sent_documents(redis_client) == [document.pk]
    assert len(fake_llm.calls) == 3
    assert waiting.polls == 1


def test_a_changed_tender_sends_only_its_new_file(
    ppip: Ppip, fake_llm: FakeClaude, redis_client: Redis
) -> None:
    answers_by_title(fake_llm, {"Payroll system": YES})
    first = listed(1, "Payroll system")
    ppip.lists(first)
    crawl.main_run.apply(throw=True)
    second = copy.deepcopy(first)
    second["documents"].append(
        second["documents"][0] | {"id": 99, "url": "/storage/99.pdf"}
    )
    ppip.lists(second)

    crawl.main_run.apply(throw=True)

    ids = Document.objects.order_by("id").values_list("pk", flat=True)
    assert sent_documents(redis_client) == list(ids)
    assert len(ids) == 2


def test_promote_fetches_a_possible_tender_and_processes_it(
    ppip: Ppip, fake_llm: FakeClaude, redis_client: Redis
) -> None:
    """The second half of the listed test: the pipeline of a promoted tender really starts."""
    answers_by_title(fake_llm, {"Metering system": answer(True, 0.5)})
    ppip.lists(listed(1, "Metering system"), listed(2, "PA system"))
    crawl.main_run.apply(throw=True)
    [row] = possible_tenders()
    assert ppip.fetched == []

    promote(f"/promote {row.tender_id}")
    crawl.fetch_tender.apply(args=(row.tender_id,), throw=True)

    assert ppip.fetched == ["/storage/1.pdf"]
    assert (last_run().mode, last_run().status) == ("ONE_TENDER", "SUCCEEDED")
    assert sent_documents(redis_client) == [Document.objects.get().pk]
    assert ProcessingLedger.objects.get().pk == row.tender_id

    crawl.main_run.apply(throw=True)  # and the next night does not do it again
    assert ppip.fetched == ["/storage/1.pdf"]
    assert len(sent_documents(redis_client)) == 1


def test_while_claude_is_away_the_run_does_not_wait_and_the_next_night_goes_on(
    ppip: Ppip, fake_llm: FakeClaude, waiting: Waiting, claude_on: LlmEnv
) -> None:
    claude_on(production_mode="off")
    answers_by_title(fake_llm, {"Payroll system": YES})
    payroll = listed(1, "Payroll system", published_at="2026-11-01 00:00:00")
    ppip.lists(payroll)
    crawl.main_run.apply(throw=True)
    assert (last_run().status, waiting.polls) == ("SUCCEEDED", 0)
    assert Tender.objects.get().is_software is None
    assert ppip.fetched == []

    claude_on(production_mode="full")
    # It is old by now, on the second page: the run reads on until it has seen it.
    old = "2026-11-02 00:00:00"
    ppip.pages([listed(2, "Vehicle tyres", published_at=old)], [payroll])
    crawl.main_run.apply(throw=True)

    assert ppip.fetched == ["/storage/1.pdf"]


def test_a_slow_claude_does_not_hold_the_portal_for_ever(
    ppip: Ppip, waiting: Waiting, settings: Any
) -> None:
    waiting.worker_runs = False
    minutes = settings.TENDERSCOUT_CONFIG.settings.classifier.wait_minutes
    ppip.lists(listed(1, "Payroll system"))
    crawl.main_run.apply(throw=True)
    assert last_run().status == "SUCCEEDED"
    assert waiting.polls == minutes * 60 / POLL_S
    assert ppip.fetched == []


def test_one_tender_that_left_the_list_or_a_busy_portal(
    ppip: Ppip, fake_llm: FakeClaude
) -> None:
    ppip.lists(listed(1, "PA system"))
    crawl.main_run.apply(throw=True)
    tender_id = Tender.objects.get().pk
    ppip.lists(listed(2, "Vehicle tyres"))
    crawl.fetch_tender.apply(args=(tender_id,), throw=True)
    assert last_run().status == "SUCCEEDED"
    assert "no longer" in (last_run().notes or "")

    runs = CrawlRun.objects.count()
    lock = PortalLock("PPIP")
    lock.acquire()
    crawl.fetch_tender.apply(args=(tender_id,), throw=True)
    lock.release()
    assert CrawlRun.objects.count() == runs
