"""Claude through the subscription, for testing: one `claude -p` process per call (§5.4, §5.4.1).

Each process starts in a new empty folder, with a new empty configuration folder as its home, so
there is no earlier session, memory, setting or plugin to pick up, and both are deleted
afterwards. It has no tools and gets only the environment listed here: an API key in the
environment would be used before the token. Flags: Claude Code documentation of 15 Dec 2026.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from django.utils import timezone
from pydantic import BaseModel

from tenderscout.llm.client import (
    CALL_TIMEOUT_S,
    MAX_OUTPUT_TOKENS,
    BaseClient,
    Meter,
    Reply,
    Usage,
)
from tenderscout.llm.errors import (
    ClaudePaused,
    LlmError,
    PauseReason,
    TruncatedOutput,
    Unavailable,
)
from tenderscout.llm.reset_time import reset_time

FLAGS = (
    "-p",
    "--output-format", "json",
    "--tools", "",  # no built-in tools,
    "--disallowedTools", "*",  # and none can be allowed by any setting
    "--strict-mcp-config",  # and no MCP servers: none is given
    "--disable-slash-commands",  # nor skills
    "--safe-mode",  # nor hooks, plugins, CLAUDE.md or agents
    "--no-session-persistence",
)  # fmt: skip
SWITCHES = {
    "CLAUDE_CODE_MAX_OUTPUT_TOKENS": str(MAX_OUTPUT_TOKENS),
    "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
    "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
    "DISABLE_AUTOUPDATER": "1",  # the version is pinned
}
UNAUTHORISED = (401, 403)
_SPEND = re.compile(r"spend limit|credit balance", re.IGNORECASE)
_USAGE = re.compile(r"hit your .{0,40}limit|usage limit reached", re.IGNORECASE)
_ACCESS = re.compile(r"not logged in|/login|authenticat|invalid api key", re.IGNORECASE)


class SubscriptionClient(BaseClient):
    mode = "subscription"

    def __init__(  # noqa: PLR0913  (all by name)
        self,
        *,
        oauth_token: str,
        time_zone: str,
        max_input_tokens: int,
        meter: Meter,
        executable: str = "claude",
        timeout_s: float = CALL_TIMEOUT_S,
    ) -> None:
        super().__init__(max_input_tokens=max_input_tokens, meter=meter)
        self._oauth_token = oauth_token
        self._time_zone = time_zone
        self._executable = executable
        self._timeout_s = timeout_s

    def _ask(
        self,
        task: str,
        system: str,
        user: str,
        schema: type[BaseModel] | None,
        model: str,
    ) -> Reply:
        result = self._run(["--model", model, "--system-prompt", system], user)
        text = str(result.get("result") or "")
        error: Exception | None = None
        if result.get("is_error"):
            error = _error(text, result.get("api_error_status"))
        elif result.get("stop_reason") == "max_tokens":
            error = TruncatedOutput("the answer was cut off at the output limit")
        session = str(result.get("session_id") or "")
        return Reply(text, _usage(result), session, error)

    def _run(self, options: list[str], prompt: str) -> dict[str, Any]:
        program = shutil.which(self._executable)
        if program is None:
            raise ClaudePaused(PauseReason.ACCESS)
        with tempfile.TemporaryDirectory(prefix="tenderscout-claude-") as folder:
            work, home = Path(folder, "work"), Path(folder, "home")
            work.mkdir()
            home.mkdir()
            try:
                done = subprocess.run(  # noqa: S603  (a fixed program, no shell)
                    [program, *FLAGS, *options],
                    input=prompt,
                    cwd=work,
                    env=self._environment(program, home),
                    capture_output=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=self._timeout_s,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                raise Unavailable("Claude Code did not answer in time") from None
        return _result(done.stdout, done.returncode)

    def _environment(self, program: str, home: Path) -> dict[str, str]:
        return SWITCHES | {
            # The program's own folder: an npm installation starts `node` from there.
            "PATH": os.pathsep.join([str(Path(program).parent), os.defpath]),
            "HOME": str(home),
            "CLAUDE_CONFIG_DIR": str(home),
            "CLAUDE_CODE_OAUTH_TOKEN": self._oauth_token,
            "TZ": self._time_zone,  # reset times are printed in local time
            "LANG": "C.UTF-8",
        }


def _result(stdout: str, code: int) -> dict[str, Any]:
    """The result object. A failed run prints one too; anything else is a broken run."""
    try:
        result = json.loads(stdout)
    except ValueError:
        result = None
    if not isinstance(result, dict) or result.get("type") != "result":
        raise Unavailable(f"Claude Code ended with code {code} and no result")
    return result


def _usage(result: dict[str, Any]) -> Usage:
    counts = result.get("usage") or {}
    names = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
    return Usage(
        tokens_in=sum(counts.get(name) or 0 for name in names),
        tokens_out=counts.get("output_tokens") or 0,
    )


def _error(message: str, status: int | None) -> Exception:
    """What a failed run means for the queue. The message decides first: limits of the plan
    come without a status of their own."""
    if _SPEND.search(message):
        until = reset_time(message, timezone.localtime())
        return ClaudePaused(PauseReason.SPEND_LIMIT, until)
    if _USAGE.search(message):
        until = reset_time(message, timezone.localtime())
        return ClaudePaused(PauseReason.USAGE_LIMIT, until)
    if status in UNAUTHORISED or _ACCESS.search(message):
        return ClaudePaused(PauseReason.ACCESS)
    if status is not None and 400 <= status < 500 and status not in (408, 409, 429):  # noqa: PLR2004
        return LlmError(f"Claude Code refused the request (HTTP {status})")
    return Unavailable(f"Claude Code failed (HTTP {status})")
