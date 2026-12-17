"""What a criterion is about and the figures it states, with the headings of real tables (§11.9.1)."""

from __future__ import annotations

from typing import Any

import pytest

from tenderscout.eligibility.wording import Topic, stated_in, topic_of

pytestmark = pytest.mark.fr("FR-030")


@pytest.mark.parametrize(
    ("text", "topic"),
    [
        ("Methodology - demonstrate understanding; staff and work plan", Topic.JUDGED),
        ("Design and Architecture - how they propose to implement", Topic.JUDGED),
        ("DEMONSTRATION/PROOF OF CONCEPT: audit planning", Topic.JUDGED),
        ("SUPPORT, SLA AND MAINTENANCE - 24/7 support", Topic.JUDGED),
        ("FUNCTIONAL REQUIREMENTS: as per Annex 1", Topic.PRODUCT),
        ("CORE COLLABORATION FEATURES: recording", Topic.PRODUCT),
        ("KEY PERSONNEL - PROJECT MANAGER-ICT", Topic.STAFF),
        ("Staff Relevant experience - each qualified staff", Topic.STAFF),
        (
            "Capacity and experience: availability of qualified audit experts",
            Topic.STAFF,
        ),
        ("Solution Architect", Topic.STAFF),
        ("Company experience in the design of systems", Topic.PROJECTS),
        ("Platform track record: multi-tenant architecture", Topic.PROJECTS),
        ("Reference letters of works for the Engineers Board", Topic.PROJECTS),
        ("ICT Authority Supplier Accreditation in security design", Topic.OTHER),
        ("Financial strength", Topic.OTHER),
        ("Colour of the cover", Topic.OTHER),
    ],
)
def test_the_first_words_say_what_a_criterion_is_about(text: str, topic: Topic) -> None:
    assert topic_of(text) is topic


def test_the_type_of_a_linked_requirement_goes_before_the_words() -> None:
    assert topic_of("Project Manager", "TRAINING") is Topic.JUDGED
    assert topic_of("Project Manager", "OTHER_TECHNICAL") is Topic.STAFF


@pytest.mark.parametrize(
    ("text", "topic", "expected"),
    [
        (
            "At least five (5) similar implementations within the last six years",
            Topic.PROJECTS,
            {"count": 5, "within_years": 6},
        ),
        ("5 marks for each project", Topic.PROJECTS, {}),
        (
            "Two projects of KES 20 million each",
            Topic.PROJECTS,
            {"count": 2, "min_value_kes": 20000000},
        ),
        ("Contracts of Kes 150,000,000 cummulatively", Topic.PROJECTS, {}),
        (
            "Degree, 5 years in IT, 3 years as manager, CV of the last ten years",
            Topic.STAFF,
            {"min_years": 5, "within_years": 10},
        ),
        ("Turnover of Kshs. 100,000,000", Topic.OTHER, {"min_value_kes": 100000000}),
    ],
)
def test_the_figures_a_criterion_states(
    text: str, topic: Topic, expected: dict[str, Any]
) -> None:
    assert stated_in(text, topic) == expected
