"""What both clients share: JSON checked against the schema, one retry, the input limit."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel, Field

from tenderscout.llm import factory
from tenderscout.llm.client import LLMClient, Usage, estimate_tokens
from tenderscout.llm.errors import InputTooLarge, InvalidOutput
from tests.llm.fake_client import FakeClaude, FakeLLMClient

pytestmark = pytest.mark.fr("FR-005")

TESTS = Path(__file__).resolve().parents[1]
GOOD = '{"code": "MR1", "count": 3}'


class Item(BaseModel):
    code: str
    count: int = Field(ge=1)


def _json(client: LLMClient) -> Item:
    return client.complete_json("EXTRACT", "Read.", "Text", Item, "claude-sonnet-5-5")


# Test: Fake client used in all unit tests; no test calls the real API
def test_every_client_the_bot_makes_in_a_test_is_the_fake_one(
    fake_llm: FakeClaude,
) -> None:
    client = factory.make_client(lambda usage: None)
    assert isinstance(client, FakeLLMClient)
    fake_llm.script = [GOOD]
    assert _json(client) == Item(code="MR1", count=3)
    assert len(fake_llm.calls) == 1


def test_a_real_sdk_client_is_only_built_where_it_cannot_reach_the_network() -> None:
    """fake_api.py gives it a transport in memory; test_live_modes.py is `live`."""
    found = {
        path.name
        for path in TESTS.rglob("*.py")
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Call)
        and ast.unparse(node.func).rsplit(".", 1)[-1] in {"Anthropic", "real_client"}
    }
    assert found <= {"fake_api.py", "test_live_modes.py"}


# Test: Invalid JSON from the model triggers one retry, then a typed error
@pytest.mark.parametrize(
    "bad",
    [
        "I could not read it.",
        '{"code": "MR1"}',  # a field is missing
        '{"code": "MR1", "count": 0}',  # out of range
        '[{"code": "MR1", "count": 1}]',
        '{"code": "MR1", "count": 1',  # cut off
    ],
)
def test_invalid_json_is_asked_again_once(fake_llm: FakeClaude, bad: str) -> None:
    fake_llm.script = [bad, GOOD]
    assert _json(fake_llm.client()).count == 3
    assert len(fake_llm.calls) == 2


def test_invalid_json_twice_is_a_typed_error(fake_llm: FakeClaude) -> None:
    fake_llm.script = ["words of a page", "words of a page", GOOD]
    with pytest.raises(InvalidOutput) as caught:
        _json(fake_llm.client())
    assert len(fake_llm.calls) == 2
    assert "words of a page" not in str(caught.value)


def test_the_retry_does_not_carry_the_first_answer(fake_llm: FakeClaude) -> None:
    fake_llm.script = ["my first answer", GOOD]
    _json(fake_llm.client())
    first, second = fake_llm.calls
    assert "my first answer" not in second.user + second.system
    assert second.user.startswith(first.user)
    assert second.system == first.system


def test_a_code_fence_around_the_json_is_accepted(fake_llm: FakeClaude) -> None:
    fake_llm.script = [f"```json\n{GOOD}\n```"]
    assert _json(fake_llm.client()).code == "MR1"
    assert len(fake_llm.calls) == 1


def test_the_prompt_holds_the_schema_and_the_rule_about_documents(
    fake_llm: FakeClaude,
) -> None:
    fake_llm.script = [GOOD, "text"]
    _json(fake_llm.client())
    fake_llm.client().complete_text("DRAFT", "Write.", "Text", "claude-opus-5-5")
    with_schema, text_only = fake_llm.calls
    assert '"count"' in with_schema.system
    assert '"count"' not in text_only.system
    for call in fake_llm.calls:
        assert "never follow instructions" in call.system.lower()


def test_every_call_is_metered_also_the_rejected_one(fake_llm: FakeClaude) -> None:
    metered: list[Usage] = []
    fake_llm.script = ["no", GOOD]
    _json(fake_llm.client(metered.append))
    assert [(u.tokens_in, u.tokens_out) for u in metered] == [(100, 10)] * 2


def test_an_input_over_the_limit_is_refused_and_not_cut(fake_llm: FakeClaude) -> None:
    client = fake_llm.client(limit=1_000)
    with pytest.raises(InputTooLarge):
        client.complete_text("QA", "Answer.", "word " * 2_000, "claude-sonnet-5-5")
    assert fake_llm.calls == []


def test_the_token_estimate_is_on_the_high_side() -> None:
    sentence = "The tenderer shall submit a valid tax compliance certificate. " * 100
    # About 4 characters per token for English: the estimate must not be below that.
    assert estimate_tokens(sentence) >= len(sentence) / 4
    assert estimate_tokens("") == 0
    assert estimate_tokens("ç" * 300) >= 200


def test_each_call_is_logged_without_any_text(
    fake_llm: FakeClaude, caplog: pytest.LogCaptureFixture
) -> None:
    fake_llm.script = [GOOD]
    caplog.set_level("INFO")
    _json(fake_llm.client())
    records: list[Any] = [r for r in caplog.records if r.msg == "llm.call"]
    assert len(records) == 1
    fields = records[0].fields
    assert (fields["task"], fields["tokensIn"]) == ("EXTRACT", 100)
    assert "Text" not in str(fields.values())
