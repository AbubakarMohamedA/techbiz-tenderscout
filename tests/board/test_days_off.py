"""The holiday and weekend warning (§14.7, go-live check A38)."""

from __future__ import annotations

import dataclasses
from datetime import date
from typing import Any

import pytest

from common.app_config_models import Holiday
from tenderscout.board import read_board
from tenderscout.board.days_off import WARNING, day_off_warning
from tests.board.nights import at, finished

pytestmark = pytest.mark.fr("FR-044")


# --- the listed test ----------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("day", "because"),
    [
        (date(2026, 12, 25), "Christmas Day"),  # on a holiday
        (date(2026, 12, 19), "weekend"),  # on a Saturday
        (date(2026, 12, 20), "weekend"),  # on a Sunday
        (date(2026, 12, 21), "weekend"),  # the Monday after it
        (date(2026, 10, 21), "Mashujaa Day"),  # the Wednesday after a Tuesday
        (date(2027, 1, 1), "New Year's Day"),
        (date(2026, 12, 28), "Boxing Day"),  # a Monday: Friday to Sunday were off
        (date(2027, 10, 12), "Mazingira Day (observed)"),  # moved from a Sunday
    ],
)
def test_on_or_right_after_a_day_off_there_is_a_warning(
    day: date, because: str
) -> None:
    warning = day_off_warning(day)
    assert warning is not None
    assert warning.startswith(WARNING)
    assert because in warning


@pytest.mark.parametrize(
    "day",
    [
        date(2026, 12, 17),  # a Thursday
        date(2026, 12, 18),  # the Friday before a weekend
        date(2026, 12, 24),  # the day before Christmas
        date(2026, 10, 22),  # two days after a holiday
        date(2026, 12, 29),
    ],
)
def test_no_warning_on_other_working_days(day: date) -> None:
    assert day_off_warning(day) is None


def test_a_holiday_gazetted_at_short_notice_comes_from_the_settings(
    settings: Any,
) -> None:
    config = settings.TENDERSCOUT_CONFIG
    extra = [Holiday(date=date(2026, 12, 30), name="Day of mourning")]
    board = config.settings.deadline_board.model_copy(update={"extra_holidays": extra})
    changed = config.settings.model_copy(update={"deadline_board": board})
    settings.TENDERSCOUT_CONFIG = dataclasses.replace(config, settings=changed)
    for day in (date(2026, 12, 30), date(2026, 12, 31)):
        assert "Day of mourning" in (day_off_warning(day) or "")


# --- on the row ---------------------------------------------------------------------------------
@pytest.mark.django_db
@pytest.mark.usefixtures("both_on", "clock")
def test_the_row_warns_for_the_closing_and_the_clarification_deadline() -> None:
    finished("MON", "2026-12-21 10:00")
    finished("WED", "2026-12-23 10:00")
    finished(
        "CLAR",
        "2027-01-14 10:00",
        clarification_deadline=at("2027-01-04 17:00"),  # a Monday
    )
    finished("PAPER", "2027-01-18 10:00", submission_method="PHYSICAL")
    rows = {row.ref: row for row in read_board().rows}
    assert rows["MON"].warnings[0].startswith(f"⚠ Closing: {WARNING}")
    assert rows["WED"].warnings == ()
    [warning] = rows["CLAR"].warnings
    assert warning.startswith(f"⚠ Clarification deadline: {WARNING}")
    assert "offices are closed" in rows["PAPER"].warnings[0]
    assert "offices are closed" not in rows["MON"].warnings[0]


@pytest.mark.django_db
@pytest.mark.usefixtures("both_on", "clock")
def test_the_day_is_the_one_in_nairobi() -> None:
    """01:00 on Saturday in Nairobi is still Friday in UTC."""
    finished("FRI", "2026-12-18 02:00")
    finished("SAT", "2026-12-19 01:00")
    rows = {row.ref: row for row in read_board().rows}
    assert rows["FRI"].warnings == ()
    assert rows["SAT"].warnings
