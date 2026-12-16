"""The real SDK on a transport in memory: nothing leaves the process, and the test sees the
exact request and the SDK's own exceptions."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

import anthropic
import httpx2
from django.conf import settings

from tenderscout.llm.client import Meter
from tenderscout.llm.client_api import ApiClient

USAGE = {
    "input_tokens": 1_000,
    "cache_creation_input_tokens": 0,
    "cache_read_input_tokens": 0,
    "output_tokens": 1,
}


def _events(text: str, stop_reason: str, usage: dict[str, int], out: int) -> str:
    message: dict[str, Any] = {
        "id": "msg_1", "type": "message", "role": "assistant", "content": [],
        "model": "claude-sonnet-5-5", "stop_reason": None, "stop_sequence": None,
        "usage": usage,
    }  # fmt: skip
    block = {"type": "text", "text": ""}
    delta = {"type": "text_delta", "text": text}
    end = {"stop_reason": stop_reason, "stop_sequence": None}
    events: list[dict[str, Any]] = [
        {"type": "message_start", "message": message},
        {"type": "content_block_start", "index": 0, "content_block": block},
        {"type": "content_block_delta", "index": 0, "delta": delta},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": end, "usage": {"output_tokens": out}},
        {"type": "message_stop"},
    ]
    return _stream(events)


def _stream(events: list[dict[str, Any]]) -> str:
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events)


@dataclass
class FakeApi:
    requests: list[httpx2.Request] = field(default_factory=list)
    reply: httpx2.Response | Exception | None = None

    def answers(
        self,
        text: str = '{"title": "ok"}',
        *,
        stop_reason: str = "end_turn",
        out: int = 500,
        usage: dict[str, int] | None = None,
    ) -> None:
        body = _events(text, stop_reason, USAGE | (usage or {}), out)
        self.reply = httpx2.Response(
            200, text=body, headers={"content-type": "text/event-stream"}
        )

    def fails(
        self,
        status: int,
        kind: str,
        message: str = "refused",
        *,
        code: str | None = None,
        **headers: str,
    ) -> None:
        error: dict[str, Any] = {"type": kind, "message": message}
        if code:
            error["details"] = {"error_code": code}
        names = {name.replace("_", "-"): value for name, value in headers.items()}
        self.reply = httpx2.Response(
            status, json={"type": "error", "error": error}, headers=names
        )

    def breaks_mid_stream(self) -> None:
        error = {"type": "overloaded_error", "message": "Overloaded"}
        self.reply = httpx2.Response(
            200,
            text=_stream([{"type": "error", "error": error}]),
            headers={"content-type": "text/event-stream"},
        )

    def _handle(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        if isinstance(self.reply, Exception):
            raise self.reply
        assert self.reply is not None
        return self.reply

    def body(self, index: int = -1) -> dict[str, Any]:
        data: dict[str, Any] = json.loads(self.requests[index].content)
        return data

    def client(self, meter: Meter = lambda usage: None) -> ApiClient:
        sdk = anthropic.Anthropic(
            api_key="fake-key",
            max_retries=0,
            http_client=httpx2.Client(transport=httpx2.MockTransport(self._handle)),
        )
        prices = settings.TENDERSCOUT_CONFIG.settings.llm.prices_usd_per_million
        return ApiClient(sdk=sdk, prices=prices, max_input_tokens=200_000, meter=meter)
