"""e-GP's list shows a title only: what is bought is on the notice, and Claude reads that too."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from tenderscout.classify.decisions import Step, ask
from tenderscout.classify.subject import MAX_NOTICE
from tenderscout.db.models import LlmTask, Tender
from tenderscout.portals.records import store_tender
from tests.classify.claude import answer
from tests.classify.tenders import egp_stub, ppip_stub, with_brief
from tests.llm.fake_client import FakeClaude

pytestmark = [pytest.mark.fr("FR-017"), pytest.mark.django_db]
Run = Callable[[], int]


def test_an_egp_tender_needs_its_notice_unless_the_title_is_clear() -> None:
    clear, _ = store_tender(egp_stub("CATERING", 1))
    vague, _ = store_tender(egp_stub("LOT 1", 2))
    likely, _ = store_tender(egp_stub("AN ERP", 3))
    assert ask(clear) is Step.NOT_WANTED
    assert ask(vague) is Step.NEEDS_NOTICE
    assert ask(likely) is Step.NEEDS_NOTICE
    assert not LlmTask.objects.exists()

    store_tender(with_brief(egp_stub("LOT 1", 2), "A REVENUE COLLECTION SYSTEM"))
    assert ask(vague) is Step.WAITING


def test_when_the_notice_does_not_open_a_likely_title_is_enough() -> None:
    vague, _ = store_tender(egp_stub("LOT 1", 2))
    likely, _ = store_tender(egp_stub("AN ERP", 3))
    assert ask(vague, notice_failed=True) is Step.NOT_WANTED
    assert Tender.objects.get(pk=vague).is_software is None  # tomorrow again
    assert ask(vague) is Step.NEEDS_NOTICE
    assert ask(likely, notice_failed=True) is Step.WAITING


def test_claude_gets_the_first_two_pages_of_a_long_notice(
    ask_claude: Run, fake_llm: FakeClaude
) -> None:
    brief = "start " + "x" * MAX_NOTICE + " LAST-WORDS"
    tender_id, _ = store_tender(with_brief(egp_stub("AN ERP", 3), brief))
    fake_llm.script = [answer(True, 0.9)]
    ask(tender_id)
    ask_claude()
    [call] = fake_llm.calls
    assert "start xxx" in call.user
    assert "LAST-WORDS" not in call.user


def test_a_tender_on_both_portals_is_judged_on_both_texts() -> None:
    first = ppip_stub("Lot 1", tender_ref="A/1/2026")
    tender_id, _ = store_tender(first)
    assert ask(tender_id) is Step.NOT_WANTED
    twin = egp_stub("Lot 1", 5, pe_name=first.pe_name, tender_ref="A/1/2026")
    assert store_tender(with_brief(twin, "AN ERP")) == (tender_id, False)
    assert ask(tender_id) is Step.WAITING
