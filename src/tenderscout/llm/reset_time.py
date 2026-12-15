"""When a limit ends, read from the message (§5.4.1 rule 2).

Claude Code prints `resets 3:45pm`, `resets Mon 12:00am` or `resets Dec 1`, the API `You will
regain access on 2026-09-01 at 00:00 UTC` (official documentation, 15 Dec 2026). It does not say
which time zone Claude Code uses: we start it with TZ set to ours, and a zone in the message
counts. A date without a time is midnight UTC.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta, tzinfo
from zoneinfo import ZoneInfo

_DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
_MONTHS = (
    "jan", "feb", "mar", "apr", "may", "jun",
    "jul", "aug", "sep", "oct", "nov", "dec",
)  # fmt: skip
_CLOCK = r"(?P<hour>\d{1,2})(?::(?P<minute>\d\d))?\s?(?P<half>[ap]m)"
_RESETS = re.compile(
    rf"resets\s+(?:(?P<day>{'|'.join(_DAYS)})[a-z]*\s+(?:at\s+)?)?"
    rf"(?:(?P<month>{'|'.join(_MONTHS)})[a-z]*\s+(?P<date>\d{{1,2}})(?:,?\s+(?:at\s+)?)?)?"
    rf"(?:{_CLOCK})?(?:\s*\((?P<zone>[^)]+)\))?",
    re.IGNORECASE,
)
_REGAIN = re.compile(r"(\d{4}-\d\d-\d\d) at (\d\d:\d\d) UTC")

MARGIN = timedelta(minutes=1)  # the limit ends during the stated minute
JUST_PASSED = timedelta(minutes=10)


def reset_time(message: str, now: datetime) -> datetime | None:
    """The stated time plus a minute, or None when there is none, when it cannot be read, or
    when it has just passed (the caller then looks again after LLM_LIMIT_RETRY_MINUTES)."""
    try:
        if regain := _REGAIN.search(message):
            stated = datetime.fromisoformat(f"{regain[1]}T{regain[2]}+00:00")
            until = stated + MARGIN if stated > now else None
        else:
            match = _RESETS.search(message)
            until = _next(match, now) if match else None
    except ValueError, KeyError:  # no such time, date or zone
        return None
    return until.astimezone(now.tzinfo) if until else None


def _next(match: re.Match[str], now: datetime) -> datetime | None:
    has_clock, has_date = match["hour"] is not None, match["month"] is not None
    if not has_clock and not has_date:
        return None
    zone: tzinfo = now.tzinfo or UTC
    if match["zone"]:
        zone = ZoneInfo(match["zone"])
    elif not has_clock:
        zone = UTC
    here = now.astimezone(zone)
    stated = here.replace(hour=0, minute=0, second=0, microsecond=0)
    if has_clock:
        stated = stated.replace(hour=_hour(match), minute=int(match["minute"] or 0))
    if has_date:
        month = _MONTHS.index(match["month"].lower()) + 1
        stated = stated.replace(month=month, day=int(match["date"]))
        if stated < here - timedelta(days=1):
            stated = stated.replace(year=stated.year + 1)
    else:
        stated = _next_day(stated, here, match["day"])
    return stated + MARGIN if stated > here else None


def _hour(match: re.Match[str]) -> int:
    hour = int(match["hour"])
    if not 1 <= hour <= 12:  # noqa: PLR2004  (a 12-hour clock)
        raise ValueError("not an hour")
    return hour % 12 + (12 if match["half"].lower() == "pm" else 0)


def _next_day(stated: datetime, here: datetime, day: str | None) -> datetime:
    """Move on to the named weekday, or to tomorrow when the time has long passed today."""
    if day:
        stated += timedelta(days=(_DAYS.index(day.lower()) - here.weekday()) % 7)
    if stated < here - JUST_PASSED:
        stated += timedelta(days=7 if day else 1)
    return stated
