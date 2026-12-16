"""What changes on loading: merged type names, pass marks in both forms, no analysis notes."""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

import pytest

from tenderscout.evaluation.fixtures import load_fixture
from tenderscout.evaluation.model import Fixture, FixtureError, PassMark
from tenderscout.evaluation.normalise import (
    REQUIREMENT_TYPES,
    canonical_type,
    pass_marks,
    thresholds,
)
from tests.evaluation.conftest import SAMPLE, edit

pytestmark = pytest.mark.fr("FR-075")


def test_pass_marks_have_marks_and_score(by_tid: dict[str, Fixture]) -> None:
    # T10 stores 40 marks; T09 and T11 store a score of 80 for the same 50-mark design.
    assert by_tid["T10"].pass_marks == (PassMark("ALL", "MARKS", 40, 80, 50),)
    assert by_tid["T09"].pass_marks == (PassMark("ALL", "SCORE", 40, 80, 50),)
    assert by_tid["T11"].pass_marks == (PassMark("ALL", "SCORE", 40, 80, 50),)
    # T04: 80 of a table that totals 80, so every mark is needed.
    assert by_tid["T04"].pass_marks == (PassMark("ALL", "MARKS", 80, 100, 80),)
    # T07: 200 marks on a score scale of 100.
    assert by_tid["T07"].pass_marks == (PassMark("ALL", "SCORE", 140, 70, 200),)
    assert by_tid["T02"].pass_marks == (PassMark("ALL", "MARKS", 75, 75, 100),)


def test_pass_marks_per_lot_without_a_number_and_not_stated(
    by_tid: dict[str, Fixture],
) -> None:
    assert by_tid["T01"].pass_marks == tuple(
        PassMark(lot, "SCORE", None, 70, None) for lot in ("1", "2", "3")
    )
    for tid in ("T03", "T13", "T16", "T18", "T20"):
        assert [p.basis for p in by_tid[tid].pass_marks] == ["ALL_ITEMS"]
    for tid in ("T05", "T12", "T14", "T15"):
        assert by_tid[tid].pass_marks == ()


@pytest.mark.parametrize("value", [["?"], 70, 0, -5, True, {"1": "seventy"}])
def test_a_pass_mark_that_cannot_be_read_is_refused(value: Any) -> None:
    with pytest.raises(FixtureError, match="pass mark"):
        pass_marks({"technical_pass_mark": {"value": value}, "criteria": []})


def test_type_names_are_merged(golden: tuple[Fixture, ...]) -> None:
    seen = {r.requirement_type for f in golden for r in f.requirements}
    assert seen <= REQUIREMENT_TYPES
    assert "BENEFICIAL_OWNERSHIP_DISCLOSURE" not in seen
    declared = {
        f.tid
        for f in golden
        for r in f.requirements
        if r.requirement_type == "TENDER_SECURING_DECLARATION"
    }
    assert declared == {"T07", "T08", "T14", "T16", "T19"}


@pytest.mark.parametrize(
    ("stage", "name", "expected"),
    [
        ("MANDATORY", "TAX_COMPLIANCE", ("TAX_COMPLIANCE", None)),
        (
            "POST_QUALIFICATION",
            "BENEFICIAL_OWNERSHIP_DISCLOSURE",
            ("BENEFICIAL_OWNERSHIP", None),
        ),
        ("MANDATORY", "ES_SEA_SH_DECLARATION", ("SEA_SH_DECLARATION", None)),
        ("TECHNICAL", "DPIA_OUTLINE", ("OTHER_TECHNICAL", "DPIA_OUTLINE")),
        ("FINANCIAL", "FIXED_PRICE", ("OTHER_FINANCIAL", "FIXED_PRICE")),
    ],
)
def test_canonical_type(
    stage: str, name: str, expected: tuple[str, str | None]
) -> None:
    assert canonical_type(stage, name, {}) == expected


@pytest.mark.parametrize(
    ("normalised", "expected"),
    [
        ({"amount_kes": 5}, "TENDER_SECURITY"),
        ({"required": False, "declaration_required": False}, "TENDER_SECURITY"),
        ({"declaration_required": True}, "TENDER_SECURING_DECLARATION"),
        ({"form": "Tender-Securing Declaration"}, "TENDER_SECURING_DECLARATION"),
        (
            {"security_kind": "TENDER_SECURING_DECLARATION"},
            "TENDER_SECURING_DECLARATION",
        ),
    ],
)
def test_a_securing_declaration_is_not_a_tender_security(
    normalised: dict[str, Any], expected: str
) -> None:
    assert canonical_type("MANDATORY", "TENDER_SECURITY", normalised) == (
        expected,
        None,
    )


def test_threshold_names_are_merged_and_notes_ignored() -> None:
    found = thresholds(
        {
            "issued_within_months": 6,
            "validity_days": [335, 336],
            "amount_kes": "1,000,000",
            "grade": " ICTA  1 ",
            "min_pct": None,
            "form": "SD1",
            "count": True,
        }
    )
    assert found == {
        "within_months": frozenset({6.0}),
        "valid_days": frozenset({335.0, 336.0}),
        "amount_kes": frozenset({1000000.0}),
        "grade": frozenset({"icta 1"}),
    }


def test_analysis_notes_are_dropped_on_loading(golden: tuple[Fixture, ...]) -> None:
    assert all("bot_implications" not in f.document for f in golden)


def test_the_method_uses_the_bots_codes(by_tid: dict[str, Fixture]) -> None:
    # RFB is not one of the blueprint's method codes (§9.7); it is an open tender.
    assert by_tid["T03"].method_code == "OPEN"
    assert by_tid["T05"].method_code == "EOI"


def test_the_bid_manager_checked_four_fixtures(golden: tuple[Fixture, ...]) -> None:
    """The first real check (blueprint §8.3.3): the Bid Manager, on 16 December 2026, with
    tender/human-check/Tender-Analysis-Check.xlsx. Change this test with every new check."""
    checked = {
        f.tid: (f.verified_by, str(f.verified_on)) for f in golden if f.is_checked
    }
    assert checked == dict.fromkeys(
        ("T04", "T08", "T12", "T21"), ("Bid Manager", "2026-12-16")
    )


def test_a_check_needs_both_a_name_and_a_date(copy_of_golden: Path) -> None:
    edit(copy_of_golden, lambda d: d.update(verified_by="A person"))
    with pytest.raises(FixtureError, match="verified_on"):
        load_fixture(copy_of_golden, SAMPLE)
    edit(copy_of_golden, lambda d: d.update(verified_on="17 December"))
    with pytest.raises(FixtureError, match="verified_on"):
        load_fixture(copy_of_golden, SAMPLE)
    edit(copy_of_golden, lambda d: d.update(verified_on="2026-12-17"))
    fixture = load_fixture(copy_of_golden, SAMPLE)
    assert fixture.checked
    assert fixture.verified_on == dt.date(2026, 12, 17)
