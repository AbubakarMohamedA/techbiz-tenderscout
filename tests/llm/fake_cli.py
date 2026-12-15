"""A fake `claude` program: a real process that records how it was started and prints a reply."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from tenderscout.llm.client_subscription import SubscriptionClient

PROGRAM = """
import json, os, pathlib, sys
here = pathlib.Path(sys.argv[0]).parent
record = dict(
    argv=sys.argv[1:],
    cwd=os.getcwd(),
    files=os.listdir("."),
    config=os.listdir(os.environ["CLAUDE_CONFIG_DIR"]),
    env=dict(os.environ),
    stdin=sys.stdin.read(),
)
number = len(list(here.glob("call-*.json")))
(here / ("call-%d.json" % number)).write_text(json.dumps(record))
open("left-behind.txt", "w").close()
reply = json.loads((here / "reply.json").read_text())
sys.stdout.write(reply["stdout"])
sys.exit(reply["code"])
"""


def result(text: str = '{"title": "ok"}', **values: Any) -> dict[str, Any]:
    """The object `claude -p --output-format json` prints."""
    return {
        "type": "result",
        "subtype": "success",
        "is_error": False,
        "result": text,
        "stop_reason": "end_turn",
        "session_id": "11111111-2222-3333-4444-555555555555",
        "total_cost_usd": 0.12,
        "usage": {
            "input_tokens": 10,
            "cache_creation_input_tokens": 20,
            "cache_read_input_tokens": 30,
            "output_tokens": 7,
        },
    } | values


class FakeCli:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.path = folder / "claude"
        self.program(PROGRAM)
        self.reply(result())

    def program(self, source: str) -> None:
        self.path.write_text(f"#!{sys.executable}\n{source}")
        self.path.chmod(0o700)

    def reply(self, body: dict[str, Any] | str, code: int = 0) -> None:
        stdout = body if isinstance(body, str) else json.dumps(body)
        (self.folder / "reply.json").write_text(
            json.dumps({"stdout": stdout, "code": code})
        )

    @property
    def calls(self) -> list[dict[str, Any]]:
        return [json.loads(p.read_text()) for p in sorted(self.folder.glob("call-*"))]

    def client(self, **values: Any) -> SubscriptionClient:
        defaults: dict[str, Any] = {
            "oauth_token": "fake-oauth",
            "time_zone": "Africa/Nairobi",
            "max_input_tokens": 60_000,
            "meter": lambda usage: None,
            "executable": str(self.path),
        }
        return SubscriptionClient(**(defaults | values))
