"""The usual time to get an item, read from the words of the Compliance Catalogue (§11.2)."""

from __future__ import annotations

import math
import re

NEVER = math.inf  # not inside a tender period

_NEVER = re.compile(r"\bcan(?:not|'t) be (?:obtained|done)\b|\btreat as long\b", re.I)
_AFTER_AWARD = re.compile(r"\baward", re.I)  # a deadline of the winner, not a time
_SAME = re.compile(r"\s*same (day|week)\b", re.I)
_TIME = re.compile(
    r"\s*(?:about |up to |at least )?(?:\d+\s*(?:-|–|to)\s*)?(\d+)\s*"
    r"(?P<working>working |business )?(day|week|month)s?\b",
    re.I,
)
_DAYS = {"day": 1, "week": 7, "month": 30}
_WORKING_DAYS_A_WEEK = 5


def days_needed(text: str | None) -> float | None:
    """Calendar days; NEVER when it cannot be had in time; None when the words do not say. The
    time has to come first: "14 days once the application is complete"."""
    if not text:
        return None
    if _NEVER.search(text):
        return NEVER
    if same := _SAME.match(text):
        return 0 if same[1].lower() == "day" else 7
    time = _TIME.match(text)
    if time is None or _AFTER_AWARD.search(text):
        return None
    days = int(time[1]) * _DAYS[time[3].lower()]
    return math.ceil(days * 7 / _WORKING_DAYS_A_WEEK) if time["working"] else days
