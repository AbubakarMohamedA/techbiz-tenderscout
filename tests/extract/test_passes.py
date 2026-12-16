"""The passes of the extraction and their order (§10.2 steps 2 and 5, FR-020)."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

import pytest

from tenderscout.audit import Action
from tenderscout.db.models import AuditLog, LlmTask
from tenderscout.extract import Progress, advance
from tests.extract.conftest import (
    SECURITY,
    TAX,
    Script,
    TenderInTest,
    item,
)
from tests.llm.fake_client import Call, FakeClaude

pytestmark = [pytest.mark.fr("FR-020"), pytest.mark.django_db]
Run = Callable[[], int]


def extract(tender: TenderInTest, ask_claude: Run) -> Progress:
    """Advance the extraction until it is finished, running Claude's tasks in between."""
    for _ in range(5):
        progress = advance(tender.id)
        if progress.state != "WAITING":
            return progress
        ask_claude()
    raise AssertionError("the extraction did not finish")


# --- the passes and their order (§10.2) ----------------------------------------------------------
def test_nothing_is_saved_until_both_passes_are_done(
    tender: TenderInTest, script: Script, ask_claude: Run
) -> None:
    chunk = tender.chunk(TAX, page=23)
    script.extract = [item(chunk, TAX, page=23)]

    assert advance(tender.id).state == "WAITING"
    assert LlmTask.objects.filter(kind="EXTRACT").count() == 1
    ask_claude()
    assert advance(tender.id).state == "WAITING"  # now the missed-items pass waits
    assert LlmTask.objects.filter(kind="MISSED_ITEMS").count() == 1
    assert tender.requirements() == []
    ask_claude()
    assert advance(tender.id).state == "DONE"
    assert len(tender.requirements()) == 1
    # Asked again: the answers are used again, Claude is not called.
    assert advance(tender.id).state == "DONE"
    assert LlmTask.objects.count() == 2


def test_the_missed_items_pass_sees_what_was_found_and_adds_what_it_finds(
    tender: TenderInTest, script: Script, ask_claude: Run, fake_llm: FakeClaude
) -> None:
    chunk = tender.chunk(f"{TAX}\n{SECURITY}", page=23)
    script.extract = [item(chunk, TAX, page=23, requirement_type="TAX_COMPLIANCE")]
    script.missed = [
        item(chunk, SECURITY, page=23, requirement_type="TENDER_SECURITY"),
        item(chunk, TAX, page=23, requirement_type="TAX_COMPLIANCE"),  # already found
    ]

    extract(tender, ask_claude)

    missed = next(c for c in fake_llm.calls if c.task == "MISSED_ITEMS")
    assert "MR4 TAX_COMPLIANCE" in missed.user
    assert [r.code for r in tender.requirements()] == ["MR4", "MR6"]
    task = LlmTask.objects.get(kind="MISSED_ITEMS")
    extract_task = LlmTask.objects.get(kind="EXTRACT")
    assert task.model != extract_task.model  # the cheaper model (§10.2 step 5)


def test_a_failed_pass_saves_nothing(
    tender: TenderInTest, script: Script, ask_claude: Run, fake_llm: FakeClaude
) -> None:
    chunk = tender.chunk(TAX, page=23)
    fake_llm.default = "not JSON"

    progress = extract(tender, ask_claude)

    assert progress.state == "FAILED"
    assert advance(tender.id).state == "FAILED"  # not asked again by itself
    assert tender.requirements() == []

    Script(fake_llm).extract = [item(chunk, TAX, page=23)]
    assert advance(tender.id, retry=True).state == "WAITING"
    assert extract(tender, ask_claude).state == "DONE"
    assert [r.code for r in tender.requirements()] == ["MR4"]


def test_a_failed_missed_items_pass_does_not_lose_the_extraction(
    tender: TenderInTest, script: Script, ask_claude: Run, fake_llm: FakeClaude
) -> None:
    chunk = tender.chunk(TAX, page=23)
    script.extract = [item(chunk, TAX, page=23)]
    answer = fake_llm.default

    def no_missed_pass(call: Call) -> str:
        assert callable(answer)
        return "broken" if call.task == "MISSED_ITEMS" else str(answer(call))

    fake_llm.default = no_missed_pass

    progress = extract(tender, ask_claude)

    assert progress.state == "DONE"
    assert progress.notes == ["the missed-items pass failed; its check is missing"]
    assert [r.code for r in tender.requirements()] == ["MR4"]


def test_items_of_a_long_document_are_merged_without_doubles(
    tender: TenderInTest,
    script: Script,
    ask_claude: Run,
    fake_llm: FakeClaude,
    claude_on: Any,
) -> None:
    claude_on(max_input_tokens=6_000)  # the system prompt and two chunks per task
    filler = " The tenderer shall comply." * 200
    chunks = [tender.chunk(f"{TAX}{filler}", page=p) for p in range(1, 6)]

    def same_item_from_every_part(call: Call) -> list[dict[str, Any]]:
        sent = [int(n) for n in re.findall(r'<chunk id="(\d+)"', call.user)]
        return [item(sent[0], TAX, page=chunks.index(sent[0]) + 1)]

    script.extract = same_item_from_every_part

    extract(tender, ask_claude)

    assert LlmTask.objects.filter(kind="EXTRACT").count() > 1
    assert [r.code for r in tender.requirements()] == ["MR4"]


def test_the_same_requirement_under_two_clause_numbers_is_kept_twice(
    tender: TenderInTest, script: Script, ask_claude: Run
) -> None:
    chunk = tender.chunk(f"{TAX}\nDS6 {TAX[4:]}", page=23)
    script.extract = [
        item(chunk, TAX, page=23, requirement_type="TAX_COMPLIANCE"),
        item(chunk, f"DS6 {TAX[4:]}", page=23, requirement_type="TAX_COMPLIANCE"),
    ]

    extract(tender, ask_claude)

    assert [r.code for r in tender.requirements()] == ["MR4", "DS6"]


def test_extracting_again_replaces_the_requirements(
    tender: TenderInTest, script: Script, ask_claude: Run
) -> None:
    chunk = tender.chunk(TAX, page=23)
    script.extract = [item(chunk, TAX, page=23)]
    extract(tender, ask_claude)
    first = tender.requirements()

    tender.chunk(SECURITY, page=24)  # an addendum was processed
    script.extract = [item(chunk, TAX, page=23)]
    extract(tender, ask_claude)

    assert len(tender.requirements()) == 1
    assert tender.requirements()[0].pk != first[0].pk
    assert AuditLog.objects.filter(action=Action.EXTRACTION).count() == 2
