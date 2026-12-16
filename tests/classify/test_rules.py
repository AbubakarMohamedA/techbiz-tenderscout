"""The keyword stage (§9.1 step 1): include and exclude words of Appendix C on real titles."""

from __future__ import annotations

import pytest
from django.conf import settings

from tenderscout.classify.rules import candidate
from tenderscout.evaluation.fixtures import load_fixtures
from tests.classify.labelled import RECALL, RECORDED, by_rules, load, score
from tests.evaluation.conftest import GOLDEN

pytestmark = pytest.mark.fr("FR-017")


def is_candidate(text: str) -> bool:
    return candidate(settings.TENDERSCOUT_CONFIG.keywords, text)


# --- the listed test -----------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("title", "expected"),
    [
        # recorded titles
        ("PROVISION OF MAINTENANCE OF COMPUTERS SOFTWARE", True),
        ("Enhancement of the Smart Academy Portal", True),
        ("COMMISSIONING OF CUSTOMER RELATIONSHIP MANAGEMENT (CRM) SYSTEM", True),
        ("Construction of a DRAINAGE  SYSTEM WITHIN WERU TOWNSHIP", False),
        ("PROVISION OF CATERING SERVICES", False),
        ("PROCUREMENT OF OFFICE STATIONERY AND RELATED SUPPLIES", False),
        ("SUPPLY AND DELIVERY OF VEHICLE TYRES", False),
        # an exclude phrase does not hide an include word next to it ...
        ("Printing services and a document management platform", True),
        ("Motor vehicle tracking software", True),
        # ... but a word inside the phrase does not count
        ("Rehabilitation of the Turkana water supply system", False),
        ("Construction of a solar system", False),
        # whole words, any case, hyphens and spaces alike
        ("WEB-PORTAL for the county", True),
        ("Supply of apples and a happy appliance", False),
        ("Penetration   testing", True),
    ],
)
def test_include_and_exclude_words_behave_as_specified(
    title: str, expected: bool
) -> None:
    assert is_candidate(title) is expected


def test_each_include_term_makes_a_candidate_and_no_exclude_phrase_does() -> None:
    words = settings.TENDERSCOUT_CONFIG.keywords
    assert [w for w in words.include if not is_candidate(f"Tender: {w}.")] == []
    assert [w for w in words.include_more if not is_candidate(f"For {w}, lot 1")] == []
    assert [w for w in words.exclude if is_candidate(f"Tender for {w}")] == []


def test_the_keyword_stage_alone_loses_almost_no_software_title() -> None:
    """Claude only sees candidates, so recall can never be better than that of this stage."""
    rows = load(RECORDED)
    found = score(rows, by_rules(rows))
    assert found.recall >= RECALL, found.missed
    # It is a filter too: most other titles never reach Claude.
    others = sum(not r.is_software for r in rows)
    assert len(found.wrongly_accepted) < others / 4, found.wrongly_accepted


def test_the_held_back_tenders_pass_the_keyword_stage_too() -> None:
    """All 21 analysed tenders are for software of some kind. The words were chosen without
    the seven held-back ones, so this counts them and prints no title."""
    fixtures = load_fixtures(GOLDEN, include_held_back=True)
    titles = [f.document["identity"]["title"]["value"] for f in fixtures if f.held_back]
    assert len(titles) == 7
    lost = sum(not is_candidate(title) for title in titles)
    assert lost == 0, f"{lost} of 7 held-back titles are lost"
