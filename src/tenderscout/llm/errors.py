"""What can go wrong with a Claude call, by what the queue does next.

Messages are our own words. They never hold model output, document text or a credential, because
they are stored in `llm_task.error`.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum


class LlmError(Exception):
    """This task cannot succeed as it is: it becomes FAILED."""


class InvalidOutput(LlmError):
    """The answer was not valid JSON for the schema, twice."""


class Refused(LlmError):
    """Claude declined to answer."""


class TruncatedOutput(LlmError):
    """The answer was cut off at the output limit, so part of it is missing."""


class InputTooLarge(LlmError):
    """The input is over LLM_MAX_INPUT_TOKENS and cannot be split further. Never cut short."""


class Unavailable(Exception):
    """A passing fault (overload, network, timeout): the same task is tried again later."""


class PauseReason(StrEnum):
    """Why no task can run now. Stored in `llm_task.error` of a WAITING_LIMIT task."""

    USAGE_LIMIT = "USAGE_LIMIT"  # the subscription's session or weekly limit
    RATE_LIMIT = "RATE_LIMIT"  # API requests or tokens per minute
    SPEND_LIMIT = "SPEND_LIMIT"  # the Claude Console limit, or no credit left
    DAILY_BUDGET = "DAILY_BUDGET"  # LLM_DAILY_BUDGET_USD
    MONTHLY_BUDGET = "MONTHLY_BUDGET"  # LLM_MONTHLY_BUDGET_USD
    ACCESS = "ACCESS"  # credential refused, or the CLI is not installed


class ClaudePaused(Exception):
    """No task can run before `resume_at` (None: Claude did not say)."""

    def __init__(self, reason: PauseReason, resume_at: datetime | None = None) -> None:
        super().__init__(reason.value)
        self.reason = reason
        self.resume_at = resume_at
