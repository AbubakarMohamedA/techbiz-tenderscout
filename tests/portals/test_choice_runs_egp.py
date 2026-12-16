"""The nightly run with the classifier on e-GP: notices are read to judge, software tenders are
downloaded, and each stored document goes to the processor exactly once."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from redis import Redis

from tenderscout.classify import possible_tenders, promote
from tenderscout.db.models import CrawlRun, Document
from tenderscout.portals.records import store_tender
from tenderscout.tasks import crawl
from tests.classify.claude import answer, answers_by_title
from tests.classify.conftest import claude_on
from tests.classify.tenders import egp_stub
from tests.documents.queued import sent_documents
from tests.llm.conftest import LlmEnv
from tests.llm.fake_client import FakeClaude
from tests.portals.choice import (
    YES,
    a_little_real_pace,
    last_run,
    only,
    sends_marked,
    waiting,
)
from tests.portals.conftest import use_crawl_settings
from tests.portals.egp_site import PACK, EgpSite

__all__ = ["a_little_real_pace", "claude_on", "only", "waiting"]
pytestmark = pytest.mark.fr("FR-017")
visible = pytest.mark.usefixtures("virtual_display")

SERVICES = "Non Consultancy Services"


@pytest.fixture
def egp_night(egp: EgpSite, only: Callable[[str], None], claude_on: LlmEnv) -> EgpSite:
    only("EGP")
    template = egp.rows[0]
    titles = {1: "CATERING", 2: "AN ERP", 3: "LOT 1", 4: "LOT 2"}
    egp.rows = [
        template
        | {
            "tenderdetailid": number,
            "tenderrefno": f"X/{number}",
            "procurementCategory": SERVICES,
            "tendertitle": title,
        }
        for number, title in titles.items()
    ]
    return egp


@visible
def test_an_egp_night_reads_notices_asks_claude_and_downloads_software(
    egp_night: EgpSite, fake_llm: FakeClaude, redis_client: Redis
) -> None:
    egp = egp_night
    answers_by_title(fake_llm, {"AN ERP": YES})

    crawl.main_run.apply(throw=True)

    assert last_run().status == "SUCCEEDED"
    assert (last_run().tenders_seen, last_run().tenders_new) == (4, 4)
    # Once to judge it (not the clear one), and the software one again for its files.
    assert [egp.opened(n) for n in (1, 2, 3, 4)] == [0, 2, 1, 1]
    assert [h for h in egp.site.hits if h.startswith(PACK)] == [f"{PACK}2"]
    documents = Document.objects.order_by("id")
    assert {d.doc_type for d in documents} == {"NOTICE", "TENDER_DOCUMENT"}
    assert sorted(sent_documents(redis_client)) == [d.pk for d in documents]

    crawl.main_run.apply(throw=True)

    # Only the notice of the software tender is looked at again, for changes (ADR 0036).
    assert [egp.opened(n) for n in (1, 2, 3, 4)] == [0, 3, 1, 1]
    assert egp.downloaded(2) == 1
    assert len(sent_documents(redis_client)) == sends_marked() == 2


@visible
def test_promote_fetches_one_egp_tender(
    egp_night: EgpSite, fake_llm: FakeClaude, redis_client: Redis
) -> None:
    egp = egp_night
    answers_by_title(fake_llm, {"AN ERP": answer(True, 0.45)})
    crawl.main_run.apply(throw=True)
    [row] = possible_tenders()
    assert "before-view-tender-notice/2/" in row.links[0]

    promote(f"/promote {row.tender_id}")
    crawl.fetch_tender.apply(args=(row.tender_id,), throw=True)

    assert last_run().mode == "ONE_TENDER"
    assert egp.downloaded(2) == 1
    assert len(sent_documents(redis_client)) == Document.objects.count() == 2


def test_a_promoted_egp_tender_is_not_fetched_while_egp_is_off(
    egp: EgpSite, only: Callable[[str], None], settings: Any, redis_client: Redis
) -> None:
    only("EGP")
    use_crawl_settings(settings, egp_enabled=False)
    tender_id, _ = store_tender(egp_stub("AN ERP", 2))
    assert "by hand" in promote(str(tender_id))
    crawl.fetch_tender.apply(args=(tender_id,), throw=True)
    assert not CrawlRun.objects.exists()
    assert egp.site.hits == []
