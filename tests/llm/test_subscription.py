"""Subscription mode against a fake `claude` program."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from tenderscout.llm.client import Usage
from tenderscout.llm.client_subscription import SubscriptionClient
from tenderscout.llm.errors import (
    ClaudePaused,
    LlmError,
    PauseReason,
    TruncatedOutput,
    Unavailable,
)
from tests.llm.conftest import Title
from tests.llm.fake_cli import FakeCli, result

pytestmark = [pytest.mark.fr("FR-005"), pytest.mark.usefixtures("clock")]


@pytest.fixture
def cli(tmp_path: Path) -> FakeCli:
    return FakeCli(tmp_path)


def _ask(client: SubscriptionClient) -> Title:
    return client.complete_json("EXTRACT", "Read.", "Text", Title, "claude-sonnet-5-5")


# Test: Subscription mode builds a CLI command with tools disabled and an empty temp working
# directory
def test_the_command_has_no_tools_and_runs_in_an_empty_temporary_folder(
    cli: FakeCli,
) -> None:
    assert _ask(cli.client()).title == "ok"
    (call,) = cli.calls
    argv = call["argv"]
    assert "-p" in argv
    assert argv[argv.index("--output-format") + 1] == "json"
    assert argv[argv.index("--model") + 1] == "claude-sonnet-5-5"
    assert argv[argv.index("--tools") + 1] == ""
    assert argv[argv.index("--disallowedTools") + 1] == "*"
    assert "--strict-mcp-config" in argv  # no MCP server brings tools back
    assert "--mcp-config" not in argv
    assert "--disable-slash-commands" in argv
    assert "--safe-mode" in argv
    assert "--bare" not in argv  # it would ignore the subscription token
    granting = ("--allowedTools", "--allowed-tools", "--add-dir", "--permission-mode")
    assert not set(granting) & set(argv)
    assert not any("dangerously" in a for a in argv)
    assert call["files"] == []
    assert call["config"] == []
    assert not Path(call["cwd"]).exists()  # deleted afterwards


# Test: Every call is a fresh session: no --continue/--resume, new empty temp directory per
# call, no conversation history passed (A42)
def test_every_call_is_a_fresh_session(cli: FakeCli) -> None:
    client = cli.client()
    client.complete_text("QA", "Answer.", "First question", "claude-sonnet-5-5")
    client.complete_text("QA", "Answer.", "Second question", "claude-sonnet-5-5")
    first, second = cli.calls
    for call in (first, second):
        resuming = {"-c", "--continue", "-r", "--resume", "--session-id", "--from-pr"}
        assert not resuming & set(call["argv"])
        assert "--no-session-persistence" in call["argv"]
        assert call["files"] == []
        assert call["config"] == []
    assert first["cwd"] != second["cwd"]
    assert first["env"]["CLAUDE_CONFIG_DIR"] != second["env"]["CLAUDE_CONFIG_DIR"]
    assert second["stdin"] == "Second question"
    assert "First question" not in json.dumps(second)


def test_the_process_gets_the_token_and_none_of_the_bots_other_secrets(
    cli: FakeCli, monkeypatch: pytest.MonkeyPatch
) -> None:
    # An API key in the environment would be used before the subscription token.
    monkeypatch.setenv("ANTHROPIC_API_KEY", "must-not-be-passed")
    monkeypatch.setenv("DATABASE_URL", "must-not-be-passed")
    _ask(cli.client())
    (call,) = cli.calls
    assert call["env"]["CLAUDE_CODE_OAUTH_TOKEN"] == "fake-oauth"
    assert "must-not-be-passed" not in json.dumps(call)
    assert "fake-oauth" not in json.dumps(call["argv"])  # visible to every local user
    assert call["env"]["HOME"] == call["env"]["CLAUDE_CONFIG_DIR"]


def test_usage_counts_cached_input_and_costs_nothing(cli: FakeCli) -> None:
    metered: list[Usage] = []
    _ask(cli.client(meter=metered.append))
    assert metered == [Usage(60, 7, Decimal(0))]


@pytest.mark.parametrize(
    ("message", "resumes"),
    [
        ("You've hit your session limit · resets 6:40am", "2027-01-04 06:41"),
        ("You've hit your weekly limit · resets Thu 12:00am", "2027-01-07 00:01"),
        ("You've hit your Opus limit · resets 3pm", "2027-01-04 15:01"),
        ("You've hit your session limit", None),
    ],
)
@pytest.mark.parametrize("code", [0, 1])
def test_a_usage_limit_pauses_until_the_stated_reset(
    cli: FakeCli, message: str, resumes: str | None, code: int
) -> None:
    cli.reply(result(message, is_error=True, api_error_status=429), code)
    with pytest.raises(ClaudePaused) as caught:
        _ask(cli.client())
    assert caught.value.reason is PauseReason.USAGE_LIMIT
    at = caught.value.resume_at
    assert (at.strftime("%Y-%m-%d %H:%M") if at else None) == resumes


@pytest.mark.parametrize(
    ("message", "status", "error", "reason"),
    [
        ("Not logged in · Please run /login", None, ClaudePaused, "ACCESS"),
        ("API Error: 401 Invalid credentials", 401, ClaudePaused, "ACCESS"),
        ("Credit balance is too low", 400, ClaudePaused, "SPEND_LIMIT"),
        ("You've hit your monthly spend limit", 429, ClaudePaused, "SPEND_LIMIT"),
        ("API Error: Request rejected (429)", 429, Unavailable, None),
        ("API Error: Repeated 529 Overloaded errors.", 529, Unavailable, None),
        ("API Error: 500 Internal server error.", 500, Unavailable, None),
        ("Prompt is too long", 400, LlmError, None),
    ],
)
def test_other_errors_by_what_the_queue_does_next(
    cli: FakeCli,
    message: str,
    status: int | None,
    error: type[Exception],
    reason: str | None,
) -> None:
    cli.reply(result(message, is_error=True, api_error_status=status), 1)
    with pytest.raises(error) as caught:
        _ask(cli.client())
    assert getattr(caught.value, "reason", None) == reason


def test_an_answer_that_mentions_a_limit_is_an_answer(cli: FakeCli) -> None:
    words = "You've hit your session limit · resets 6:40am"
    cli.reply(result(json.dumps({"title": words})))
    assert _ask(cli.client()).title == words


def test_a_cut_off_answer_is_an_error(cli: FakeCli) -> None:
    cli.reply(result(stop_reason="max_tokens"))
    with pytest.raises(TruncatedOutput):
        _ask(cli.client())


@pytest.mark.parametrize("output", ["", "not json", "[]", '{"type": "other"}'])
def test_output_that_is_not_a_result_is_tried_again_later(
    cli: FakeCli, output: str
) -> None:
    cli.reply(output, 1)
    with pytest.raises(Unavailable):
        _ask(cli.client())


def test_a_missing_program_pauses_the_queue(cli: FakeCli) -> None:
    with pytest.raises(ClaudePaused) as caught:
        _ask(cli.client(executable=str(cli.folder / "missing")))
    assert caught.value.reason is PauseReason.ACCESS


def test_a_call_that_takes_too_long_is_stopped(cli: FakeCli) -> None:
    cli.program("import time\ntime.sleep(30)\n")
    with pytest.raises(Unavailable):
        _ask(cli.client(timeout_s=0.5))
