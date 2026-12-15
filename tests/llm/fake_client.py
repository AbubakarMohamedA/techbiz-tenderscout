"""The fake LLMClient of README §4.4: recorded replies, no network, no process.

It sits under the real validation, retry and metering code (BaseClient), so a test sees what
the bot would do with that reply. A reply is text, a Pydantic model, an exception to raise, or
a function of the call that returns one of these.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal

from pydantic import BaseModel

from tenderscout.llm.client import BaseClient, Meter, Reply, Usage


@dataclass(frozen=True)
class Call:
    task: str
    system: str
    user: str
    model: str


type Answer = str | BaseModel | Exception
type Scripted = Answer | Callable[[Call], Answer]


def _ignore(usage: Usage) -> None:
    """The default meter."""


@dataclass
class FakeClaude:
    """What Claude will answer, in order, and every call that was made. When the script is
    empty, `default` is the answer."""

    script: list[Scripted] = field(default_factory=list)
    default: Scripted = '{"title": "ok"}'
    calls: list[Call] = field(default_factory=list)
    cost: Decimal = Decimal("0.0100")

    def client(self, meter: Meter = _ignore, limit: int = 60_000) -> FakeLLMClient:
        return FakeLLMClient(self, meter, limit)

    def answer(self, call: Call) -> str:
        self.calls.append(call)
        reply = self.script.pop(0) if self.script else self.default
        if callable(reply):
            reply = reply(call)
        if isinstance(reply, Exception):
            raise reply
        return reply if isinstance(reply, str) else reply.model_dump_json()


class FakeLLMClient(BaseClient):
    mode = "fake"

    def __init__(self, claude: FakeClaude, meter: Meter, limit: int) -> None:
        super().__init__(max_input_tokens=limit, meter=meter)
        self._claude = claude

    def _ask(
        self,
        task: str,
        system: str,
        user: str,
        schema: type[BaseModel] | None,
        model: str,
    ) -> Reply:
        text = self._claude.answer(Call(task, system, user, model))
        return Reply(text, Usage(100, 10, self._claude.cost))
