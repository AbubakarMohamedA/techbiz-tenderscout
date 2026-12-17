"""The points a tender publishes for a criterion, as steps or per item (§11.9.1). The prose is that of
the workbooks of T08, T09, T11 and T17, shortened."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from tenderscout.eligibility.bands import Scale, Unit, read_bands, states_points

pytestmark = pytest.mark.fr("FR-030")


def read(text: str, limit: Any, bands: Any = None) -> Scale | None:
    return read_bands(text, bands, Decimal(str(limit)))


def marks(scale: Scale | None, *values: Any) -> list[float]:
    assert scale is not None
    return [float(scale.marks(Decimal(str(value)))) for value in values]


def test_steps_written_in_the_text() -> None:
    text = "Over 3 years - 5 Marks; 2-3 years – 3 Marks; 1-2 years - 2 Marks"
    scale = read(text, 5)
    assert marks(scale, 4, 3.5, 3, 2, 1.5, 1, 0.5) == [5, 5, 3, 3, 2, 2, 0]
    assert scale is not None
    assert scale.unit is Unit.YEARS


def test_days_and_above_and_below() -> None:
    scale = read("•30 DAYS AND ABOVE – 10MKS •BELOW 30DAYS – 0MKS", 10)
    assert scale is not None
    assert scale.unit is Unit.DAYS
    assert marks(scale, 30, 29) == [10, 0]


@pytest.mark.parametrize(
    ("text", "limit", "expected"),
    [
        ("Three letters (EACH LETTER IS 5MKS)", 15, [0, 5, 15, 15]),
        ("5 Marks for each project", 10, [0, 5, 10, 10]),
        ("Attach Five completion certificates (4 marks each)", 20, [0, 4, 12, 20]),
        ("2.5 marks per completion certificate", 10, [0, 2.5, 7.5, 10]),
    ],
)
def test_points_for_each_item(text: str, limit: int, expected: list[float]) -> None:
    scale = read(text, limit)
    assert scale is not None
    assert scale.unit is Unit.COUNT
    assert marks(scale, 0, 1, 3, 9) == expected


@pytest.mark.parametrize(
    ("condition", "met", "not_met"),
    [
        ("3+ projects", 3, 2),
        ("at least 3 projects", 3, 2),
        ("3 or more projects", 3, 2),
        ("more than 3 projects", 4, 3),
        (">3 projects", 4, 3),
        ("3 projects", 3, 4),
        ("fewer than 3 projects", 2, 3),
        ("no projects", 0, 1),
        ("3 to 5 projects", 5, 6),
        ("KES 1.5M and above", 1500000, 1499999),
        ("Kshs. 1,500,000 or more", 1500000, 1499999),
        ("Grade 2", 2, 1),
    ],
)
def test_the_conditions_of_stored_bands(condition: str, met: int, not_met: int) -> None:
    scale = read("x", 5, [{"if": condition, "marks": 5}])
    assert marks(scale, met, not_met) == [5, 0]


def test_none_has_the_unit_of_the_other_bands() -> None:
    bands = [{"if": "3+ projects", "marks": 5}, {"if": "none", "marks": 1}]
    assert marks(read("x", 5, bands), 0, 1, 3) == [1, 0, 5]
    assert read("x", 5, bands[1:]) is None  # none of what?


def test_a_stored_band_can_be_per_item_and_can_leave_out_the_unit() -> None:
    assert marks(read("x", 9, [{"if": "each project", "marks": 3}]), 2, 5) == [6, 9]
    scale = read("Years in business", 5, [{"if": "10+", "marks": 5}])
    assert scale is not None
    assert scale.unit is Unit.YEARS


@pytest.mark.parametrize(
    "bands",
    [
        [{"if": "a good plan", "marks": 5}],
        [{"if": "3+ projects", "marks": 6}],  # more than the criterion has
        [{"if": "3+ projects", "marks": 5}, {"if": "2 years", "marks": 1}],
        [{"if": "3+ projects of 2 sites", "marks": 5}],
        [{"marks": 5}],
        [{"if": "3+ projects", "marks": "five"}],
        [{"if": "each project", "marks": 3}, {"if": "3 projects", "marks": 5}],
        [{"if": "10+", "marks": 5}],  # of what?
        "text",
    ],
)
def test_bands_that_cannot_be_read_are_not_guessed(bands: Any) -> None:
    assert read("Experience", 5, bands) is None


@pytest.mark.parametrize(
    ("text", "limit"),
    [
        ("Tier 1 - 6 Marks Tier 2: 4 Marks Tier 3 and below: 0 Marks", 6),
        ("List of sites 1 mark per site, copies of contract – 1 mark per site", 20),
        (
            "Over 3 years – 5 Marks for each staff 2-3 years – 3 Marks for each staff",
            10,
        ),
        ("Degree – 4 marks, 3 years' experience – 3 marks", 7),
        ("Over 3 years - 4 marks, 1-3 years - 2 marks", 5),  # the maximum is missing
        ("3 marks for each project", 10),  # does not add up
        ("10+ years 5 marks", 5),  # the lower steps were left out
    ],
)
def test_prose_that_is_not_fully_understood_is_not_used(text: str, limit: int) -> None:
    assert read(text, limit) is None
    assert states_points(text, None, Decimal(limit))


def test_text_without_points_or_with_only_the_maximum_states_none() -> None:
    assert not states_points("Valid ISO certificate", None, Decimal(5))
    assert not states_points("Valid ISO certificate (5 marks)", None, Decimal(5))
    assert not states_points("Valid ISO certificate", [], Decimal(5))
    assert states_points("Plan", [{"if": "good", "marks": 5}], Decimal(5))
