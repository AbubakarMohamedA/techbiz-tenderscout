"""Claude through the Anthropic SDK with the organisation's API key, for production (§5.4).

One stateless Messages request per call. The answer is streamed because the SDK asks for that
with a large output limit; nothing is used before it is complete.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from datetime import datetime, timedelta
from decimal import ROUND_CEILING, Decimal
from typing import Any

import anthropic
from anthropic.types import OutputConfigParam, TextBlockParam
from django.utils import timezone
from pydantic import BaseModel

from common.app_config_models import ModelPrices
from tenderscout.llm.client import MAX_OUTPUT_TOKENS, BaseClient, Meter, Reply, Usage
from tenderscout.llm.errors import (
    ClaudePaused,
    LlmError,
    PauseReason,
    Refused,
    TruncatedOutput,
    Unavailable,
)
from tenderscout.llm.reset_time import reset_time

# The passes that read the same documents one after the other (§18.4.1). A cache write costs
# 1.25 times the input, so tasks that read a text once do without.
CACHED_TASKS = frozenset({"EXTRACT", "MISSED_ITEMS", "METHOD", "SUBMISSION"})
DOCUMENTS_END = "</documents>"
CENT_FRACTION = Decimal("0.0001")  # llm_task.cost_usd has four decimals

_SPEND = re.compile(r"API usage limits|credit balance", re.IGNORECASE)
_TRUNCATED = ("max_tokens", "model_context_window_exceeded")


class ApiClient(BaseClient):
    mode = "api_key"

    def __init__(
        self,
        *,
        sdk: anthropic.Anthropic,
        prices: Mapping[str, ModelPrices],
        max_input_tokens: int,
        meter: Meter,
    ) -> None:
        super().__init__(max_input_tokens=max_input_tokens, meter=meter)
        self._sdk = sdk
        self._prices = prices

    def _ask(
        self,
        task: str,
        system: str,
        user: str,
        schema: type[BaseModel] | None,
        model: str,
    ) -> Reply:
        try:
            with self._sdk.messages.stream(
                model=model,
                max_tokens=MAX_OUTPUT_TOKENS,
                system=system,
                messages=[{"role": "user", "content": _blocks(task, user)}],
                output_config=_output_config(schema),
            ) as stream:
                message = stream.get_final_message()
        except anthropic.APIStatusError as refused:
            raise _error(refused) from None
        except anthropic.APIError as failed:  # no connection, or no answer in time
            raise Unavailable(type(failed).__name__) from None
        problem: Exception | None = None
        if message.stop_reason == "refusal":
            problem = Refused("Claude declined to answer")
        elif message.stop_reason in _TRUNCATED:
            problem = TruncatedOutput("the answer was cut off at the output limit")
        text = "".join(block.text for block in message.content if block.type == "text")
        return Reply(text, self._usage(message.usage, model), message.id, problem)

    def _usage(self, counts: anthropic.types.Usage, model: str) -> Usage:
        written = counts.cache_creation_input_tokens or 0
        hit = counts.cache_read_input_tokens or 0
        total = counts.input_tokens + written + hit
        prices = self._prices[model]
        long = prices.long_prompt
        rate = long if long and total > long.above_tokens else prices
        cost = (
            counts.input_tokens * rate.input
            + written * rate.cache_write
            + hit * rate.cache_hit
            + counts.output_tokens * rate.output
        ) / 1_000_000
        rounded = cost.quantize(CENT_FRACTION, rounding=ROUND_CEILING)
        return Usage(total, counts.output_tokens, rounded)


def _blocks(task: str, user: str) -> list[TextBlockParam]:
    documents, end, question = user.rpartition(DOCUMENTS_END)
    if task not in CACHED_TASKS or not end or not question:
        return [{"type": "text", "text": user}]
    cached: TextBlockParam = {
        "type": "text",
        "text": documents + end,
        "cache_control": {"type": "ephemeral"},
    }
    return [cached, {"type": "text", "text": question}]


def _output_config(
    schema: type[BaseModel] | None,
) -> OutputConfigParam | anthropic.Omit:
    """The schema is always in the prompt too. The API also enforces it, except when it has an
    object with free keys: the API would then only ever return {} there."""
    if schema is None or any(_free_keys(schema.model_json_schema())):
        return anthropic.omit
    definition = anthropic.transform_schema(schema)
    return {"format": {"type": "json_schema", "schema": definition}}


def _free_keys(node: Any) -> Iterator[bool]:
    if isinstance(node, dict):
        if node.get("type") == "object" and not node.get("properties"):
            yield True
        for value in node.values():
            yield from _free_keys(value)
    elif isinstance(node, list):
        for value in node:
            yield from _free_keys(value)


def _error(error: anthropic.APIStatusError) -> Exception:
    """What a refused request means for the queue. An error inside the stream comes with HTTP
    status 200, so the type in the body counts as well."""
    status, kind = error.status_code, error.type
    message = error.api_message or ""
    if (
        status == 402  # noqa: PLR2004
        or (error.error_code or "").endswith("spend_limit_reached")
        or _SPEND.search(message)
    ):
        until = reset_time(message, timezone.localtime())
        return ClaudePaused(PauseReason.SPEND_LIMIT, until)
    if status == 429 or kind == "rate_limit_error":  # noqa: PLR2004
        return ClaudePaused(PauseReason.RATE_LIMIT, _retry_after(error))
    if status in (401, 403):
        return ClaudePaused(PauseReason.ACCESS)
    if status in (200, 408, 409) or status >= 500:  # noqa: PLR2004
        return Unavailable(f"the Claude API failed (HTTP {status})")
    return LlmError(f"the Claude API refused the request (HTTP {status}, {kind})")


def _retry_after(error: anthropic.APIStatusError) -> datetime | None:
    seconds = error.response.headers.get("retry-after", "")
    if not seconds.isdecimal():
        return None
    return timezone.localtime() + timedelta(seconds=int(seconds))
