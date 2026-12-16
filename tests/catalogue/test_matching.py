"""Different wordings of one requirement are one catalogue item (§15.5 step 4)."""

from __future__ import annotations

import pytest

from tenderscout.catalogue.definitions import definitions
from tenderscout.catalogue.matching import match
from tenderscout.evaluation.fixtures import load_fixtures
from tests.evaluation.conftest import GOLDEN

pytestmark = pytest.mark.fr("FR-024")


@pytest.mark.parametrize(
    ("kind", "text"),
    [
        (None, "Valid tax compliance certificate"),
        (None, "Current certificate of tax compliance"),
        ("OTHER_MANDATORY", "A current certificate of TAX COMPLIANCE from KRA"),
        ("TAX_COMPLIANCE", "Copy of the certificate issued by KRA"),
    ],
)
def test_wordings_of_tax_compliance_are_one_item(kind: str | None, text: str) -> None:
    assert match(kind, text) == ({"TAX_COMPLIANCE"}, True)


@pytest.mark.parametrize(
    ("kind", "text", "keys"),
    [
        ("KEY_STAFF", "Project Manager: PMP; signed CV",
         {"KEY_STAFF_PROJECT_MANAGER", "KEY_STAFF_CVS"}),
        ("CERTIFICATION_ISO", "Valid ISO 9001 and ISO/IEC 27001:2022",
         {"ISO_9001", "ISO_27001"}),
        ("TAX_COMPLIANCE", "Valid KRA certificate and eTIMS registration",
         {"TAX_COMPLIANCE", "ETIMS_REGISTERED"}),
        ("TENDER_SECURITY", "Signed Tender-Securing Declaration form",
         {"TENDER_SECURING_DECLARATION"}),
        ("TENDER_SECURITY", "Tender security of KES 600,000 from a bank",
         {"TENDER_SECURITY"}),
        ("FINANCIAL_CAPACITY", "Average annual turnover of KES 20M",
         {"TURNOVER_AVG_3Y"}),
    ],
)  # fmt: skip
def test_broad_types_are_told_apart_by_their_wording(
    kind: str, text: str, keys: set[str]
) -> None:
    assert match(kind, text) == (keys, True)


def test_an_item_that_is_stated_as_not_required_is_not_asked_for() -> None:
    text = "Tender security SHALL NOT be required"
    assert match("TENDER_SECURITY", text) == (set(), True)


def test_product_and_offer_requirements_are_no_catalogue_items() -> None:
    text = "The system exports the tax compliance certificate"
    assert match("FUNCTIONAL_REQUIREMENT", text) == (set(), True)


def test_a_type_without_an_item_becomes_one_and_unknown_wording_is_reported() -> None:
    body = {"PROFESSIONAL_BODY"}
    assert match("PROFESSIONAL_BODY", "Member of a body") == (body, True)
    assert match("OTHER_MANDATORY", "Something never seen") == (set(), False)
    assert match("KEY_STAFF", "Two drivers") == (set(), False)
    assert match(None, "") == (set(), False)


def test_the_rules_find_the_items_of_the_analysed_tenders() -> None:
    """The requirements of the 14 tenders that are not held back, against the items the synthesis
    counts for them from the analyses' own checklists. Neither list was checked by a person."""
    expected, found = set(), set()
    for fixture in load_fixtures(GOLDEN):
        expected |= {(fixture.tid, i.key) for i in definitions().items
                     if fixture.tid in i.tenders}  # fmt: skip
        for item in fixture.requirements:
            keys = match(item.requirement_type, item.text)[0]
            found |= {(fixture.tid, key) for key in keys}
    missed = sorted(expected - found)
    assert len(expected & found) / len(expected) >= 0.85, missed
