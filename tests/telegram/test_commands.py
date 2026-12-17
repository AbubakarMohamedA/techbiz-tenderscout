"""Every command of §14.3, typed in the main chat. Each is run through the bot itself."""

from __future__ import annotations

from datetime import date

import pytest

from tenderscout.checklists import load_sample
from tenderscout.db.models import (
    ComplianceItem,
    StaffProfile,
)
from tenderscout.telegram.bot import UNKNOWN
from tenderscout.telegram.commands import LATER
from tests.telegram.fake_api import OWNER, Ask, FakeApi, datas

pytestmark = [
    pytest.mark.fr("FR-043"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("telegram_on", "redis_client"),
]


# The table of §14.3. /checklist, /training and others have forms of their own below.
BLUEPRINT = """today open tender pack pursue skip watch gaps deadlines comply staff stats outcome
status rerun registrations registered rfqtargets framework regcheck pewebsite promote ask submitted
clarify clashes training email ack audit library buildprogress fullcheck buyers top checklist
link""".split()


# --- the listed test ----------------------------------------------------------------------------
@pytest.mark.parametrize("command", BLUEPRINT)
def test_every_command_answers_in_the_main_chat(
    command: str, ask: Ask, api: FakeApi
) -> None:
    answers = ask(f"/{command}")
    assert answers
    assert all(chat == OWNER for chat, _ in api.sent)
    assert "did not work" not in answers[0]
    assert answers[0] != UNKNOWN
    if command in LATER:  # says which part of the build brings it, and does nothing
        assert LATER[command] in answers[0]


def test_commands_of_other_parts_are_named_as_not_built_yet() -> None:
    """When one of these FRs is built, its command leaves the list."""
    assert set(LATER) < set(BLUEPRINT)
    assert len(LATER) == 19


def test_an_unknown_command_and_a_failing_one(
    ask: Ask, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert "I do not know" in ask("/nothing")[0]
    monkeypatch.setattr("tenderscout.telegram.lists.best_chances", lambda: 1 / 0)
    [answer] = ask("/top")
    assert "did not work (ZeroDivisionError)" in answer
    assert ask("/help")  # the bot goes on


# --- registers ----------------------------------------------------------------------------------
def test_comply_staff_and_promote(ask: Ask) -> None:
    ask("/comply TAX_COMPLIANCE true 30/06/2027")
    item = ComplianceItem.objects.get(key="TAX_COMPLIANCE")
    assert (item.held, item.valid_until, item.updated_by) == (
        True,
        date(2027, 6, 30),
        "OWNER",
    )
    ask('/staff@x_bot PM-1 "Project Manager" bachelors 12')
    assert StaffProfile.objects.get().years_experience == 12
    assert "/promote <id>" in ask("/promote")[0]


def test_checklist_questions_have_buttons(ask: Ask, api: FakeApi) -> None:
    load_sample()
    answers = ask("/checklist RFQ")
    assert "RFQ" in answers[0]
    data = [d for rows in api.buttons for d in datas(rows)]
    assert "c1:TAX_COMPLIANCE" in data
    assert all(len(rows) <= 10 for rows in api.buttons)
    ask("press:c0:TAX_COMPLIANCE")
    assert ComplianceItem.objects.get(key="TAX_COMPLIANCE").held is False
