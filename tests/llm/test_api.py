"""API mode: the request the SDK sends, what an answer costs, and what each error means."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import httpx2
import pytest
from pydantic import BaseModel

from tenderscout.llm.client import Usage
from tenderscout.llm.errors import (
    ClaudePaused,
    LlmError,
    Refused,
    TruncatedOutput,
    Unavailable,
)
from tests.llm.conftest import Title
from tests.llm.fake_api import FakeApi

pytestmark = [pytest.mark.fr("FR-005"), pytest.mark.usefixtures("clock")]

SONNET = "claude-sonnet-5-5"


@pytest.fixture
def api() -> FakeApi:
    fake = FakeApi()
    fake.answers()
    return fake


def _ask(api: FakeApi, task: str = "CLASSIFY", user: str = "Text") -> Title:
    return api.client().complete_json(task, "Read.", user, Title, SONNET)


def test_one_stateless_request_with_the_schema_and_no_tools(api: FakeApi) -> None:
    client = api.client()
    client.complete_json("CLASSIFY", "Read.", "First", Title, SONNET)
    client.complete_json("CLASSIFY", "Read.", "Second", Title, SONNET)
    body = api.body()
    assert body["model"] == SONNET
    assert len(body["messages"]) == 1  # no conversation is carried along (A42)
    assert body["messages"][0]["role"] == "user"
    assert "First" not in str(body)
    assert "tools" not in body
    sent = body["output_config"]["format"]
    assert sent["type"] == "json_schema"
    assert sent["schema"]["additionalProperties"] is False


def test_text_has_no_output_format(api: FakeApi) -> None:
    api.answers("A draft.")
    assert api.client().complete_text("DRAFT", "Write.", "Text", SONNET) == "A draft."
    assert "output_config" not in api.body()


class Open(BaseModel):
    values: dict[str, Any]


def test_a_schema_with_free_keys_is_left_to_the_prompt(api: FakeApi) -> None:
    """The API would only ever return {} for such a field, and the value would be lost."""
    api.answers('{"values": {"years": 5}}')
    answer = api.client().complete_json("EXTRACT", "Read.", "Text", Open, SONNET)
    assert answer.values == {"years": 5}
    assert "output_config" not in api.body()


def test_documents_read_in_several_passes_are_cached(api: FakeApi) -> None:
    user = "<documents>\nLong text\n</documents>\n\nWhich forms are asked for?"
    _ask(api, "EXTRACT", user)
    documents, question = api.body()["messages"][0]["content"]
    assert documents["cache_control"] == {"type": "ephemeral"}
    assert documents["text"].endswith("</documents>")
    assert documents["text"] + question["text"] == user
    assert "cache_control" not in question


def test_a_single_pass_does_not_pay_for_a_cache_write(api: FakeApi) -> None:
    _ask(api, "CLASSIFY", "<documents>\nText\n</documents>\n\nSoftware?")
    assert "cache_control" not in str(api.body())


HAIKU = "claude-haiku-5-5"


@pytest.mark.parametrize(
    "case",
    [
        (SONNET, {"input_tokens": 1_000_000}, 0, 1_000_000, "2.0000"),
        (SONNET, {"input_tokens": 0}, 1_000_000, 0, "10.0000"),
        # 5-minute cache writes cost 1.25 times the input, hits 0.05 times (§18.4.1).
        (SONNET, {"cache_creation_input_tokens": 100_000}, 0, 101_000, "0.2520"),
        (SONNET, {"cache_read_input_tokens": 100_000}, 0, 101_000, "0.0120"),
        (HAIKU, {"input_tokens": 100_000}, 10_000, 100_000, "0.0150"),
        # Haiku costs five times as much when the whole prompt is over 100,000 tokens.
        (HAIKU, {"cache_read_input_tokens": 100_000, "input_tokens": 1}, 10_000, 100_001, "0.0301"),
        ("claude-opus-5-5", {"input_tokens": 10}, 0, 10, "0.0001"),  # rounded up
    ],
)  # fmt: skip
def test_tokens_and_cost(
    api: FakeApi, case: tuple[str, dict[str, int], int, int, str]
) -> None:
    model, usage, out, tokens_in, cost = case
    metered: list[Usage] = []
    api.answers("Text", out=out, usage=usage)
    api.client(metered.append).complete_text("QA", "Answer.", "Text", model)
    assert metered == [Usage(tokens_in, out, Decimal(cost))]


@pytest.mark.parametrize(
    ("stop_reason", "error"),
    [
        ("refusal", Refused),
        ("max_tokens", TruncatedOutput),
        ("model_context_window_exceeded", TruncatedOutput),
    ],
)
def test_an_unfinished_answer_is_never_used_but_is_paid_for(
    api: FakeApi, stop_reason: str, error: type[Exception]
) -> None:
    metered: list[Usage] = []
    api.answers(stop_reason=stop_reason)
    with pytest.raises(error):
        api.client(metered.append).complete_text("QA", "Answer.", "Text", SONNET)
    assert metered[0].cost_usd > 0


@pytest.mark.parametrize(
    "case",
    [
        (429, "rate_limit_error", {"retry_after": "90"}, "RATE_LIMIT", "01-04 02:15"),
        (429, "rate_limit_error", {}, "RATE_LIMIT", None),
        (
            429,
            "rate_limit_error",
            {
                "code": "enforced_spend_limit_reached",
                "message": "You will regain access on 2027-02-01 at 00:00 UTC.",
            },
            "SPEND_LIMIT",
            "02-01 03:01",
        ),
        (
            400,
            "invalid_request_error",
            {"message": "You have reached your specified API usage limits. Wait."},
            "SPEND_LIMIT",
            None,
        ),
        (402, "billing_error", {}, "SPEND_LIMIT", None),
        (401, "authentication_error", {}, "ACCESS", None),
        (403, "permission_error", {}, "ACCESS", None),
    ],
)
def test_limits_and_refused_keys_pause_the_queue(
    api: FakeApi, case: tuple[int, str, dict[str, str], str, str | None]
) -> None:
    status, kind, extra, reason, resumes = case
    api.fails(status, kind, **extra)
    with pytest.raises(ClaudePaused) as caught:
        _ask(api)
    assert caught.value.reason == reason
    at = caught.value.resume_at
    assert (at.strftime("%m-%d %H:%M") if at else None) == resumes


def test_passing_faults_are_tried_again_later(api: FakeApi) -> None:
    for status, kind in ((500, "api_error"), (529, "overloaded_error")):
        api.fails(status, kind)
        with pytest.raises(Unavailable):
            _ask(api)
    api.breaks_mid_stream()
    with pytest.raises(Unavailable):
        _ask(api)
    for fault in (httpx2.ConnectError("down"), httpx2.ReadTimeout("slow")):
        api.reply = fault
        with pytest.raises(Unavailable):
            _ask(api)


def test_a_wrong_request_fails_without_repeating_the_message(api: FakeApi) -> None:
    api.fails(400, "invalid_request_error", "prompt: words of a page")
    with pytest.raises(LlmError) as caught:
        _ask(api)
    assert "400" in str(caught.value)
    assert "words of a page" not in str(caught.value)
