"""A stand-in for Claude that classifies: it answers by the title in the question."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from tests.llm.fake_client import Call, FakeClaude


def answer(
    is_software: bool, confidence: float, *subtypes: str, reason: str = "as scripted"
) -> str:
    return json.dumps(
        {
            "is_software": is_software,
            "confidence": confidence,
            "subtypes": list(subtypes),
            "reason": reason,
        }
    )


NO = answer(False, 0.05)


def answers_by_title(claude: FakeClaude, answers: Mapping[str, str]) -> None:
    """From now on, the answer whose title is in the question; NO for any other tender."""

    def reply(call: Call) -> Any:
        return next((a for title, a in answers.items() if title in call.user), NO)

    claude.default = reply
