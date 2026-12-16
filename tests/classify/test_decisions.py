"""Both stages for one recorded tender: what is stored, what Claude is asked, and when a tender is
judged again."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal
from typing import Any

import pytest

from tenderscout.classify.decisions import Step, apply_answers, ask, unsettled
from tenderscout.db.models import AuditLog, LlmTask, Tender
from tenderscout.llm.queue import Priority
from tenderscout.tasks import llm
from tests.classify.claude import answer
from tests.classify.tenders import recorded
from tests.llm.fake_client import FakeClaude

pytestmark = [pytest.mark.fr("FR-017"), pytest.mark.django_db]
Run = Callable[[], int]


def decisions(tender: Tender) -> list[dict[str, Any]]:
    rows = AuditLog.objects.filter(
        action="DECISION", entity="tender_classification", entity_id=str(tender.pk)
    ).order_by("id")
    return [r.details for r in rows]


def test_a_tender_without_a_software_word_is_decided_without_claude() -> None:
    tender = recorded("Supply of vehicle tyres")
    assert ask(tender.pk) is Step.NOT_WANTED
    tender.refresh_from_db()
    assert (tender.is_software, tender.software_confidence) == (False, None)
    assert not LlmTask.objects.exists()
    [decision] = decisions(tender)
    assert (decision["outcome"], decision["by"]) == ("NOT_SOFTWARE", "RULES")
    assert decision["tender_id"] == tender.pk

    assert ask(tender.pk) is Step.NOT_WANTED  # the next night: nothing is written again
    assert len(decisions(tender)) == 1


def test_claude_confirms_a_candidate(ask_claude: Run, fake_llm: FakeClaude) -> None:
    fake_llm.script = [
        answer(True, 0.91, "ERP", "SUPPORT_MAINTENANCE", reason="An ERP")
    ]
    tender = recorded("Supply of an ERP", description="Design and roll out")

    assert ask(tender.pk) is Step.WAITING
    assert Tender.objects.get(pk=tender.pk).is_software is None
    [task] = LlmTask.objects.all()
    assert (task.kind, task.tender_id) == ("CLASSIFY", tender.pk)
    assert task.priority == Priority.NIGHTLY
    assert "ERP" not in str(task.input_ref)  # references only (§5.4.1)
    ask_claude()

    assert ask(tender.pk) is Step.WANTED
    tender.refresh_from_db()
    assert tender.is_software is True
    assert tender.software_confidence == Decimal("0.910")
    assert tender.software_subtype == ["ERP", "SUPPORT_MAINTENANCE"]
    [decision] = decisions(tender)
    assert (decision["by"], decision["reason"]) == ("CLAUDE", "An ERP")
    assert decision["task_id"] == task.pk
    [call] = fake_llm.calls
    assert call.task == "CLASSIFY"
    entity = tender.pe.name if tender.pe else "?"
    for shown in ("Supply of an ERP", "Design and roll out", entity, tender.category):
        assert str(shown) in call.user
    assert "hosts, licenses, supports or maintains" in call.system


@pytest.mark.parametrize(
    ("reply", "outcome", "is_software"),
    [
        (answer(True, 0.6), "SOFTWARE", True),
        (answer(True, 0.59), "POSSIBLE", None),
        (answer(False, 0.4), "POSSIBLE", None),
        (answer(True, 0.39), "NOT_SOFTWARE", False),
        (answer(False, 0.95), "NOT_SOFTWARE", False),
    ],
)
def test_the_confidence_bands(
    ask_claude: Run,
    fake_llm: FakeClaude,
    reply: str,
    outcome: str,
    is_software: bool | None,
) -> None:
    fake_llm.script = [reply]
    tender = recorded("Supply of a system")
    ask(tender.pk)
    ask_claude()
    ask(tender.pk)
    tender.refresh_from_db()
    assert decisions(tender)[0]["outcome"] == outcome
    assert tender.is_software is is_software


def test_answers_are_stored_as_soon_as_claude_gave_them(
    ask_claude: Run, fake_llm: FakeClaude
) -> None:
    """Not only by the next crawl: the LLM worker's own job does it."""
    fake_llm.script = [answer(True, 0.9)]
    tender = recorded("Supply of a system")
    ask(tender.pk)
    assert unsettled([tender.pk]) == {tender.pk}
    llm.run_queue.apply(throw=True)
    tender.refresh_from_db()
    assert tender.is_software is True
    assert unsettled([tender.pk]) == set()
    apply_answers()
    assert len(decisions(tender)) == 1


def test_an_unchanged_tender_is_never_asked_about_twice(
    ask_claude: Run, fake_llm: FakeClaude
) -> None:
    tender = recorded("Supply of a system")
    fake_llm.script = [answer(False, 0.1)]
    for _ in range(3):
        ask(tender.pk)
        ask_claude()
    assert len(fake_llm.calls) == 1
    assert ask(tender.pk) is Step.NOT_WANTED


def test_a_changed_title_is_judged_again_unless_it_was_already_wanted(
    ask_claude: Run, fake_llm: FakeClaude
) -> None:
    tender = recorded("Supply of tyres")
    assert ask(tender.pk) is Step.NOT_WANTED
    recorded("Supply of fleet software")
    assert ask(tender.pk) is Step.WAITING
    fake_llm.script = [answer(True, 0.9)]
    ask_claude()
    assert ask(tender.pk) is Step.WANTED
    recorded("Supply of tyres")
    assert ask(tender.pk) is Step.WANTED  # its changes must still be followed
    assert len(fake_llm.calls) == 1


def test_an_answer_about_an_older_text_is_not_used(
    ask_claude: Run, fake_llm: FakeClaude
) -> None:
    tender = recorded("Supply of a system")
    ask(tender.pk)
    fake_llm.script = [answer(True, 0.9)]
    ask_claude()
    recorded("Supply of a drip feeding system")
    apply_answers()
    tender.refresh_from_db()
    assert tender.is_software is None
    assert ask(tender.pk) is Step.WAITING


def test_new_keywords_judge_again_what_the_rules_turned_down(settings: Any) -> None:
    tender = recorded("Supply of tyres")
    ask(tender.pk)
    config = settings.TENDERSCOUT_CONFIG
    more = [*config.keywords.include_more, "tyres"]
    keywords = config.keywords.model_copy(update={"include_more": more})
    settings.TENDERSCOUT_CONFIG = replace(config, keywords=keywords)
    assert ask(tender.pk) is Step.WAITING


def test_a_call_for_supplier_registration_always_goes_to_claude(
    ask_claude: Run, fake_llm: FakeClaude
) -> None:
    """Its categories are in the documents, so its title says nothing about software (§9.5)."""
    fake_llm.script = [answer(True, 0.7, "HOSTING_CLOUD")]
    tender = recorded("Registration of suppliers of stationery", registration_call=True)
    assert ask(tender.pk) is Step.WAITING
    ask_claude()
    ask(tender.pk)
    tender.refresh_from_db()
    assert tender.software_subtype == ["REGISTRATION_CALL", "HOSTING_CLOUD"]
    assert "Supplier registration call: yes" in fake_llm.calls[0].user


def test_a_cancelled_tender_is_not_asked_about() -> None:
    tender = recorded("Supply of a system", terminated=True)
    assert ask(tender.pk) is Step.NOT_WANTED
    assert not LlmTask.objects.exists()
    assert decisions(tender) == []


def test_a_failed_task_leaves_the_tender_undecided_and_is_tried_again(
    ask_claude: Run, fake_llm: FakeClaude
) -> None:
    fake_llm.script = ["no JSON", "no JSON", answer(True, 0.9)]
    tender = recorded("Supply of a system")
    ask(tender.pk)
    ask_claude()
    tender.refresh_from_db()
    assert tender.is_software is None
    assert unsettled([tender.pk]) == set()  # nothing to wait for tonight
    assert ask(tender.pk) is Step.WAITING  # the next night
    ask_claude()
    assert ask(tender.pk) is Step.WANTED
