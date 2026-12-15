"""Check five-field cron expressions (minute hour day-of-month month day-of-week).

Accepts what Celery Beat's crontab accepts in numeric form: `*`, a number, a range `a-b`, a
step `*/n` or `a-b/n`, and comma-separated lists of these. Names (MON, JAN) are not accepted,
so a typo cannot slip through as a name.
"""

from __future__ import annotations

import re

_FIELDS = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))
_PART = re.compile(r"^(\*|(\d{1,2})(?:-(\d{1,2}))?)(?:/(\d{1,2}))?$")


def _part_ok(part: str, low: int, high: int) -> bool:
    match = _PART.fullmatch(part)
    if match is None:
        return False
    _, start, end, step = match.groups()
    if step is not None and int(step) == 0:
        return False
    if start is None:  # "*" or "*/n"
        return True
    first = int(start)
    last = int(end) if end is not None else first
    return low <= first <= last <= high


def is_valid_cron(expression: str) -> bool:
    fields = expression.split()
    if len(fields) != len(_FIELDS):
        return False
    return all(
        all(_part_ok(part, low, high) for part in field.split(","))
        for field, (low, high) in zip(fields, _FIELDS, strict=True)
    )
