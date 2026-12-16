"""Reading "resets ..." from the limit messages of Claude Code and the API."""

from __future__ import annotations

from datetime import datetime

import pytest

from tenderscout.llm.reset_time import reset_time
from tests.llm.conftest import EAT, NIGHT

pytestmark = pytest.mark.fr("FR-005")


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("resets 3:45pm", datetime(2027, 1, 4, 15, 46, tzinfo=EAT)),
        ("resets 12:30am", datetime(2027, 1, 5, 0, 31, tzinfo=EAT)),  # tomorrow
        ("resets 12pm", datetime(2027, 1, 4, 12, 1, tzinfo=EAT)),
        ("resets Mon 12:00am", datetime(2027, 1, 11, 0, 1, tzinfo=EAT)),  # next Monday
        ("resets Mon 9:00am", datetime(2027, 1, 4, 9, 1, tzinfo=EAT)),  # this morning
        # A zone in the message counts.
        ("resets 6am (UTC)", datetime(2027, 1, 4, 9, 1, tzinfo=EAT)),
        ("resets 6am (Africa/Nairobi)", datetime(2027, 1, 4, 6, 1, tzinfo=EAT)),
        ("resets Feb 1", datetime(2027, 2, 1, 3, 1, tzinfo=EAT)),  # midnight UTC
        ("resets Jan 9 at 5pm", datetime(2027, 1, 9, 17, 1, tzinfo=EAT)),
        ("resets Jan 9, 5pm", datetime(2027, 1, 9, 17, 1, tzinfo=EAT)),
        (
            "You will regain access on 2027-02-01 at 00:00 UTC.",
            datetime(2027, 2, 1, 3, 1, tzinfo=EAT),
        ),
        # The stated minute has just passed: check again soon, not tomorrow.
        ("resets 2:14am", None),
        ("resets 2:10am", None),
        ("resets soon", None),
        ("resets 25:99pm", None),
        ("resets 6am (Mars/Base)", None),
        ("resets Feb 30", None),
        ("no time at all", None),
    ],
)
def test_the_stated_reset_time(message: str, expected: datetime | None) -> None:
    assert reset_time(message, NIGHT) == expected


def test_a_date_that_has_passed_is_next_year() -> None:
    december = datetime(2026, 12, 30, 12, 0, tzinfo=EAT)
    expected = datetime(2027, 1, 2, 3, 1, tzinfo=EAT)
    assert reset_time("resets Jan 2", december) == expected
