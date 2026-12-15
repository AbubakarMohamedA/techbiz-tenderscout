"""Expected and found requirements are paired by stage, type and threshold, not by wording."""

from __future__ import annotations

from typing import Any

import pytest

from tenderscout.evaluation.matching import match_requirements
from tenderscout.evaluation.model import Requirement

pytestmark = pytest.mark.fr("FR-075")


def requirement(
    requirement_type: str,
    text: str,
    normalised: dict[str, Any] | None = None,
    **changes: str,
) -> Requirement:
    return Requirement(
        stage=changes.get("stage", "MANDATORY"),
        code=changes.get("code", ""),
        requirement_type=requirement_type,
        type_label=None,
        text=text,
        normalised=normalised or {},
        lot_no=changes.get("lot_no", "ALL"),
        citation=None,
    )


SECURITY = requirement(
    "TENDER_SECURITY",
    "Tender security of KES 500,000 valid for 150 days",
    {"amount_kes": 500000, "validity_days": 150},
    code="MR4",
)


def test_different_wording_for_the_same_item_matches() -> None:
    found = requirement(
        "TENDER_SECURITY",
        "A bank guarantee for five hundred thousand shillings must accompany the bid",
        {"amount_kes": "500,000", "valid_days": 150},
        code="4",
    )
    result = match_requirements([SECURITY], [found])
    assert result.matched == ((SECURITY, found),)
    assert (result.missed, result.wrong_threshold, result.extra) == ((), (), ())


@pytest.mark.parametrize(
    "normalised",
    [
        {"amount_kes": 600000, "valid_days": 150},
        {"amount_kes": 500000, "valid_days": 120},
        {"amount_kes": 500000},  # the validity is not stated: also not the same item
        {},
    ],
)
def test_the_same_wording_with_a_different_threshold_is_rejected(
    normalised: dict[str, Any],
) -> None:
    found = requirement("TENDER_SECURITY", SECURITY.text, normalised, code="MR4")
    result = match_requirements([SECURITY], [found])
    assert result.matched == ()
    assert result.wrong_threshold == ((SECURITY, found),)
    assert result.missed == ()


def test_stage_and_type_must_agree() -> None:
    other_type = requirement("BID_VALIDITY", SECURITY.text, dict(SECURITY.normalised))
    other_stage = requirement(
        "TENDER_SECURITY", SECURITY.text, dict(SECURITY.normalised), stage="FINANCIAL"
    )
    result = match_requirements([SECURITY], [other_type, other_stage])
    assert result.missed == (SECURITY,)
    assert result.extra == (other_type, other_stage)


def test_a_found_item_answers_one_expected_item_only() -> None:
    lots = [
        requirement("TENDER_SECURITY", f"Lot {n}", {"amount_kes": n}, lot_no=str(n))
        for n in (1, 2, 3)
    ]
    found = requirement("TENDER_SECURITY", "Lot 2 security", {"amount_kes": 2})
    result = match_requirements(lots, [found])
    assert result.matched == ((lots[1], found),)
    assert result.missed == (lots[0], lots[2])


def test_either_of_two_conflicting_values_is_accepted() -> None:
    # T09 asks for 335 days in one place and 336 in another.
    expected = requirement("TENDER_SECURITY", "a", {"validity_days": [335, 336]})
    found = requirement("TENDER_SECURITY", "b", {"valid_days": 336})
    assert match_requirements([expected], [found]).matched == ((expected, found),)


def test_a_general_type_needs_the_same_code_or_similar_words() -> None:
    nda = requirement("OTHER_MANDATORY", "Signed non-disclosure agreement", code="MR9")
    ink = requirement("OTHER_MANDATORY", "Bids are written in indelible ink", code="7")
    assert match_requirements([nda], [ink]).missed == (nda,)

    reworded = requirement("OTHER_MANDATORY", "Non-disclosure agreement, signed")
    assert match_requirements([nda], [ink, reworded]).matched == ((nda, reworded),)
    same_code = requirement(
        "OTHER_MANDATORY", "Confidentiality undertaking", code="mr9"
    )
    assert match_requirements([nda], [same_code]).matched == ((nda, same_code),)
