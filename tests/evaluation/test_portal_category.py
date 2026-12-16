"""The fixtures' category is the one on the portal's list, never the one of the document template.

The analyses had guessed GOODS from the template for nine tenders. A person's lookup on the live
portals on 15 December 2026 (portal-samples/category-check/RESULTS.md, outside this repository)
found that none of them is Goods.
"""

from __future__ import annotations

import pytest

from tenderscout.evaluation.model import Fixture

pytestmark = pytest.mark.fr("FR-013")

# Tender → category and method as listed on the portal.
LISTED = {
    "T06": ("CONSULTANCY", "RFP"),
    "T07": ("NON_CONSULTANCY", "OPEN"),
    "T09": ("NON_CONSULTANCY", "OPEN"),
    "T10": ("NON_CONSULTANCY", "OPEN"),
    "T11": ("NON_CONSULTANCY", "OPEN"),
    "T15": ("NON_CONSULTANCY", "RFQ"),
    "T16": ("NON_CONSULTANCY", "OPEN"),
    "T19": ("NON_CONSULTANCY", "DIRECT"),
    "T21": ("NON_CONSULTANCY", "OPEN"),
}


def test_the_nine_goods_type_tenders_have_the_portals_category_and_method(
    golden: tuple[Fixture, ...],
) -> None:
    identities = {f.tid: f.document["identity"] for f in golden}
    found = {
        tid: (identities[tid]["portal_category"], identities[tid]["method"])
        for tid in LISTED
    }
    assert found == LISTED


def test_no_sample_tender_is_goods_on_the_portal(golden: tuple[Fixture, ...]) -> None:
    categories = {f.document["identity"]["portal_category"] for f in golden}
    assert categories == {"CONSULTANCY", "NON_CONSULTANCY"}
