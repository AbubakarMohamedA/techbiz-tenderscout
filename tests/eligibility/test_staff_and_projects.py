"""Key staff against the role profiles, and similar projects against the portfolio (§11.1)."""

from __future__ import annotations

from typing import Any

import pytest

from tenderscout.db.models import PortfolioProject, RequirementMatch
from tenderscout.eligibility import assess
from tenderscout.embeddings import embed_texts
from tests.eligibility.asking import DAYS_LEFT, asking, in_days, profile, the_match

pytestmark = [pytest.mark.fr("FR-029"), pytest.mark.django_db]
MANAGER = "Project Manager/Team Leader: bachelor's degree, 10 yrs experience, PMP"
TEN = {"min_years": 10}


def staff(text: str, **values: Any) -> RequirementMatch:
    row = {"text": text, "requirement_type": "KEY_STAFF", "stage": "TECHNICAL"}
    return the_match(assess(asking(row | values).pk))


def test_a_suitable_profile_is_named() -> None:
    skills = {"PMP": True}
    profile("PM-1", "Project Manager", years_experience=12, certifications=skills)
    found = staff(MANAGER, normalised=TEN)
    assert found.status == "MET"
    assert "PM-1" in (found.explanation or "")


def test_too_few_years_is_not_met_and_a_hard_gap_when_mandatory() -> None:
    profile("PM-1", "Project Manager", certifications={"PMP": True})
    found = staff(MANAGER, normalised=TEN, stage="MANDATORY")
    assert found.status == "NOT_MET"
    assert found.assessment is not None
    assert found.assessment.verdict == "NOT_ELIGIBLE"


@pytest.mark.parametrize(
    ("ours", "status"),
    [
        ({"available": False}, "PARTIAL"),
        ({"certifications": {}}, "UNKNOWN"),
        ({"certifications": {"PMP": False}}, "NOT_MET"),
        ({"highest_degree": "diploma"}, "NOT_MET"),
    ],
)
def test_what_the_best_profile_lacks_decides(ours: dict[str, Any], status: str) -> None:
    values = {"years_experience": 12, "certifications": {"PMP": True}} | ours
    profile("PM-1", "Project Manager", **values)
    assert staff(MANAGER, normalised=TEN).status == status


def test_years_that_the_quote_does_not_state_are_for_a_person() -> None:
    profile("PM-1", "Project Manager", certifications={"PMP": True})
    doubtful = {"min_years": 10, "unconfirmed": ["min_years"]}
    assert staff(MANAGER, normalised=doubtful).status == "UNKNOWN"


def test_no_profiles_at_all_is_a_question() -> None:
    found = staff(MANAGER, normalised=TEN, stage="MANDATORY")
    assert found.status == "UNKNOWN"
    assert found.assessment is not None
    assert found.assessment.verdict == "NEEDS_REVIEW"


def test_a_role_we_have_nobody_for_is_not_met() -> None:
    profile("DEV-1", "Lead Developer")
    assert staff(MANAGER, normalised=TEN).status == "NOT_MET"


def test_what_is_an_advantage_is_not_asked() -> None:
    profile("ARCH-1", "Solution Architect")
    asked = "Solution Architect: BSc Computer Science (Masters an advantage)"
    assert staff(asked).status == "MET"
    assert staff(f"{asked}, TOGAF").status == "UNKNOWN"  # TOGAF is not recorded
    assert staff("Solution Architect: Master's degree").status == "NOT_MET"


def test_certificates_joined_by_and_are_all_needed() -> None:
    profile("PM-1", "Project Manager", certifications={"PMP": True, "ITIL": False})
    assert staff("Project Manager: PMP or ITIL").status == "MET"
    assert staff("Project Manager: PMP and ITIL").status == "NOT_MET"


def test_two_people_asked_for_need_two_profiles() -> None:
    profile("DEV-1", "Lead Developer")
    two = {"count": 2}
    assert staff("Software Developers: BSc", normalised=two).status == "NOT_MET"
    profile("DEV-2", "Software Developer")
    assert staff("Software Developers: BSc", normalised=two).status == "MET"


@pytest.mark.parametrize(
    ("text", "status"),
    [
        ("CV and certificate for Project Manager-ICT, with a degree", "MET"),
        ("At least one (1) qualified Project Manager", "MET"),
        ("Copies of academic certificates for all key experts", "MET"),  # to attach
        ("Records Management Expert with a degree", "UNKNOWN"),
        ("CVs of two other personnel with an ICT degree", "UNKNOWN"),
        ("Project Manager and Solution Architect with degrees", "UNKNOWN"),
    ],
)
def test_the_role_is_read_from_the_words(text: str, status: str) -> None:
    profile("PM-1", "Project Manager")
    assert staff(text).status == status


# Similar projects ------------------------------------------------------------------------------


def project(name: str, **values: Any) -> None:
    defaults = {
        "contract_value_kes": 6000000,
        "end_date": in_days(-300),
        "has_completion_cert": True,
    }
    PortfolioProject.objects.create(name=name, **(defaults | values))


def projects(count: int = 2, **values: Any) -> RequirementMatch:
    row = {
        "text": "Similar projects of KES 5M each, with completion certificates",
        "requirement_type": "SIMILAR_PROJECTS",
        "stage": "TECHNICAL",
        "normalised": {"count": count, "min_value_kes": 5000000, "within_years": 5},
    }
    return the_match(assess(asking(row | values).pk))


def test_enough_projects_are_met_and_named() -> None:
    project("Revenue system")
    project("Records system")
    found = projects()
    assert found.status == "MET"
    assert "Revenue system" in (found.explanation or "")
    assert found.evidence_project is not None


@pytest.mark.parametrize(
    "short",
    [
        {"contract_value_kes": 1000000},
        {"contract_value_kes": None},
        {"end_date": in_days(-365 * 7)},
        {"end_date": in_days(DAYS_LEFT + 60)},
        {"has_completion_cert": False},
    ],
)
def test_projects_that_do_not_fit_do_not_count(short: dict[str, Any]) -> None:
    project("Revenue system")
    project("Other system", **short)
    found = projects()
    assert found.status == "PARTIAL"
    assert "1 of 2" in (found.explanation or "")


def test_the_most_similar_projects_are_picked(fake_embedder: Any) -> None:
    text = "Similar projects of KES 5M each, with completion certificates"
    near, far = embed_texts([text, "cleaning of offices and gardens"])
    project("Revenue system", embedding=near, end_date=in_days(-600))
    project("Cleaning", embedding=far)
    found = projects(1)
    assert found.evidence_project is not None
    assert found.evidence_project.name == "Revenue system"


def test_a_contract_value_we_never_reached_is_a_hard_gap() -> None:
    project("Small system", contract_value_kes=1000000)
    found = projects(1, stage="MANDATORY")
    assert found.status == "NOT_MET"
    assert found.assessment is not None
    assert found.assessment.verdict == "NOT_ELIGIBLE"


def test_recommendation_letters_count_projects_with_a_reference() -> None:
    project("Revenue system", has_reference=True)
    project("Records system", has_reference=False)
    letters: dict[str, Any] = {
        "text": "Recommendation letters",
        "requirement_type": "CLIENT_REFERENCES",
        "stage": "TECHNICAL",
    }
    one, two = {"normalised": {"count": 1}}, {"normalised": {"count": 2}}
    assert the_match(assess(asking(letters | one).pk)).status == "MET"
    assert the_match(assess(asking(letters | two).pk)).status == "PARTIAL"
