"""Numbers in requirements: read into plain values, and checked against the quoted words."""

from __future__ import annotations

import pytest

from tenderscout.extract.numbers import normalise, numbers_in, unconfirmed

pytestmark = pytest.mark.fr("FR-020")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Kshs. 150,000.00", {150000}),
        ("KES 5M", {5000000}),
        ("KES 2.5 million", {2500000}),
        ("Ksh 300k", {300000}),
        ("one hundred and twenty (120) days", {120}),
        ("five years", {5}),
        ("twenty-one days", {21}),
        ("at least three (3) similar assignments", {3}),
        ("70%", {70}),
        ("seventy percent", {70}),
        ("KES 1.2 billion", {1200000000}),
        ("no figures here", set()),
    ],
)
def test_numbers_in_words_and_figures(text: str, expected: set[float]) -> None:
    assert numbers_in(text) == expected


def test_a_number_is_not_read_inside_a_longer_one() -> None:
    assert 5 not in numbers_in("KES 500,000")
    assert 2026 in numbers_in("valid for the year 2026")


@pytest.mark.parametrize(
    ("normalised", "expected"),
    [
        ({"amount_kes": "Kshs. 150,000"}, {"amount_kes": 150000}),
        ({"valid_days": "120 days"}, {"valid_days": 120}),
        ({"min_value_kes": "KES 5M"}, {"min_value_kes": 5000000}),
        ({"pass_mark": "70%"}, {"pass_mark": 70}),
        ({"min_pct": 40.0}, {"min_pct": 40}),
        ({"turnover": 1.5}, {"turnover": 1.5}),
        ({"form": "bank guarantee"}, {"form": "bank guarantee"}),
        ({"must_be_valid_on": "closing_date"}, {"must_be_valid_on": "closing_date"}),
        ({"declaration_required": True}, {"declaration_required": True}),
        ({"amount_kes": None}, {"amount_kes": None}),
        ({"amount_kes": "not stated"}, {"amount_kes": "not stated"}),
        ({"years": ["2023", 2024]}, {"years": [2023, 2024]}),
    ],
)
def test_values_are_normalised(
    normalised: dict[str, object], expected: dict[str, object]
) -> None:
    assert normalise(normalised) == expected


def test_numbers_that_the_snippet_does_not_state_are_unconfirmed() -> None:
    snippet = "at least three (3) similar assignments in the last five (5) years"
    assert unconfirmed({"count": 3, "within_years": 5}, snippet) == []
    assert unconfirmed({"count": 3, "within_years": 7}, snippet) == ["within_years"]
    assert unconfirmed({"years": [2023, 2024]}, "audited accounts 2023 and 2025") == [
        "years"
    ]


def test_dates_flags_and_shares_are_not_figures_to_find() -> None:
    snippet = "Tender security of 2% of the tender sum"
    values = {"valid_until": "2027-04-16", "required": True, "share": 0.02, "pct": 2}
    assert unconfirmed(values, snippet) == []
