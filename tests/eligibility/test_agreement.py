"""Verdict agreement with the Bid Manager (A6)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tests.eligibility.agreement import AGREEMENT, agreement, load_review

pytestmark = pytest.mark.fr("FR-029")


# --- the listed test -----------------------------------------------------------------------------
@pytest.mark.quality
def test_the_verdicts_agree_with_the_bid_manager_on_20_tenders() -> None:
    """A6 itself: `make quality`. It fails until the Bid Manager has reviewed 20 tenders."""
    rows = load_review()
    assert agreement(rows) >= AGREEMENT, [r for r in rows if r.bot != r.bid_manager]


# --- the measuring itself ------------------------------------------------------------------------
def review(path: Path, agreeing: int, other: int, **values: Any) -> Path:
    tenders = [
        {
            "reference": f"T/{n}",
            "bot": "ELIGIBLE",
            "bid_manager": "ELIGIBLE" if n < agreeing else "NOT_ELIGIBLE",
        }
        for n in range(agreeing + other)
    ]
    data = {"reviewed_by": "BID_MANAGER", "tenders": tenders} | values
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_17_of_20_is_enough_and_16_is_not(tmp_path: Path) -> None:
    assert agreement(load_review(review(tmp_path / "a", 17, 3))) >= AGREEMENT
    assert agreement(load_review(review(tmp_path / "b", 16, 4))) < AGREEMENT


def test_anything_but_20_reviews_by_the_bid_manager_proves_nothing(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="20 tenders"):
        load_review(tmp_path / "none.json")
    with pytest.raises(ValueError, match="by the Bid Manager"):
        load_review(review(tmp_path / "m", 20, 0, reviewed_by="MACHINE"))
    with pytest.raises(ValueError, match="20 different"):
        load_review(review(tmp_path / "few", 19, 0))
    odd = [
        {"reference": f"T/{n}", "bot": "YES", "bid_manager": "YES"} for n in range(20)
    ]
    with pytest.raises(ValueError, match="one of the four"):
        load_review(review(tmp_path / "odd", 0, 0, tenders=odd))
