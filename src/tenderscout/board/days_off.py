"""Kenyan public holidays and weekends around a deadline (§14.7): offices are closed, so a bid on
paper cannot be delivered on those days."""

from __future__ import annotations

from datetime import date, timedelta
from functools import cache
from typing import Any

import holidays
from django.conf import settings

WARNING = "Holiday before closing: deliver/submit early"
WEEKEND = "weekend"
_SATURDAY = 5


def day_off_warning(day: date) -> str | None:
    """For a deadline on a day off, or on the working day right after one. It names every day off
    in a row: after Christmas on a Friday, Monday is the first working day."""
    last = day if _day_off(day) else day - timedelta(days=1)
    names: list[str] = []
    while name := _day_off(last):
        names.insert(0, name)
        last -= timedelta(days=1)
    if not names:
        return None
    return f"{WARNING} ({', '.join(dict.fromkeys(names))})"


def is_working_day(day: date) -> bool:
    return _day_off(day) is None


def _day_off(day: date) -> str | None:
    """Why offices are closed; None on a working day."""
    board = settings.TENDERSCOUT_CONFIG.settings.deadline_board
    for extra in board.extra_holidays:  # gazetted at short notice
        if extra.date == day:
            return str(extra.name)
    if name := _kenya().get(day):
        return str(name)
    return WEEKEND if day.weekday() >= _SATURDAY else None


@cache
def _kenya() -> Any:
    """The package adds each year when it is first asked for."""
    return holidays.country_holidays("KE")
