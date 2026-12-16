"""Recall and precision of both stages (§9.4, A2)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from tests.classify.claude import answer, answers_by_title
from tests.classify.labelled import (
    PRECISION,
    RECALL,
    RECORDED,
    Labelled,
    classify,
    load,
    load_by_a_person,
    score,
)
from tests.llm.conftest import LlmEnv
from tests.llm.fake_client import FakeClaude

pytestmark = [pytest.mark.fr("FR-017"), pytest.mark.django_db]
Run = Callable[[], int]


# --- the listed test -----------------------------------------------------------------------------
def test_recall_and_precision_on_the_recorded_titles(
    ask_claude: Run, fake_llm: FakeClaude
) -> None:
    """The whole classifier on 142 recorded titles. Claude is a fake here: right about the
    candidates, but for one false alarm. So this shows what the rules, the thresholds and the
    queue lose, not how good Claude is: that is the live test below."""
    rows = load(RECORDED)
    software = {r.title: answer(True, 0.9) for r in rows if r.is_software}
    false_alarm = next(r.title for r in rows if "FUEL CARD SYSTEM" in r.title)
    answers_by_title(fake_llm, software | {false_alarm: answer(True, 0.7)})

    found = score(rows, classify(rows, ask_claude))

    assert found.recall >= RECALL, found.missed
    assert found.precision >= PRECISION, found.wrongly_accepted
    assert found.wrongly_accepted == (false_alarm,)


@pytest.mark.live
def test_a2_on_200_titles_labelled_by_a_person(
    claude_on: LlmEnv, settings: Any, ask_claude: Run
) -> None:
    """A2 itself: `make live`, with a Claude credential exported. At most 200 short calls."""
    llm = settings.TENDERSCOUT_ENV.llm
    if not (llm.oauth_token if llm.auth_mode == "subscription" else llm.api_key):
        pytest.fail("A2 needs the Claude credential of LLM_AUTH_MODE")
    rows = load_by_a_person()
    found = score(rows, classify(rows, ask_claude))
    assert found.recall >= RECALL, found.missed
    assert found.precision >= PRECISION, found.wrongly_accepted


# --- the measuring itself ------------------------------------------------------------------------
def test_a_missed_title_and_a_wrong_one_lower_recall_and_precision() -> None:
    rows = [Labelled("1", "a", True), Labelled("2", "b", True)]
    rows.append(Labelled("3", "c", False))
    found = score(rows, {"a", "c"})
    assert (found.recall, found.precision) == (0.5, 0.5)
    assert (found.missed, found.wrongly_accepted) == (("b",), ("c",))


def test_machine_labels_or_too_few_titles_cannot_pass_a2(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="labelled by a person"):
        load_by_a_person(tmp_path / "none.json")
    with pytest.raises(ValueError, match="made by a person"):
        load_by_a_person(RECORDED)
    few = tmp_path / "few.json"
    few.write_text('{"labelled_by": "BID_MANAGER", "titles": []}', encoding="utf-8")
    with pytest.raises(ValueError, match="100 software"):
        load_by_a_person(few)


def test_the_live_test_says_what_it_needs(claude_on: LlmEnv, settings: Any) -> None:
    claude_on(oauth_token="", api_key="")
    run: Any = test_a2_on_200_titles_labelled_by_a_person
    with pytest.raises(pytest.fail.Exception, match="A2 needs the Claude credential"):
        run(claude_on, settings, lambda: 0)
