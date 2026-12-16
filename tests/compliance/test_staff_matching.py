"""Key-staff requirements against the role profiles (§11.1, §12.3). All profiles are made up."""

from __future__ import annotations

from typing import Any

import pytest

from tenderscout.compliance import (
    Criterion,
    Degree,
    Gap,
    KeyStaffNeed,
    StaffMatch,
    match_key_staff,
)
from tenderscout.db.models import StaffProfile

pytestmark = [pytest.mark.fr("FR-028"), pytest.mark.django_db]


def add(code: str, role: str, **values: Any) -> None:
    defaults = {"highest_degree": "bachelors", "years_experience": 12}
    StaffProfile.objects.create(code=code, role=role, **(defaults | values))


def match(role: str | None = "Project Manager", **asked: Any) -> StaffMatch:
    [found] = match_key_staff([KeyStaffNeed(role=role, **asked)])
    return found


@pytest.fixture
def pm() -> None:
    add("PM-1", "Project Manager", certifications={"PMP": True, "PRINCE2": False})


@pytest.mark.usefixtures("pm")
def test_a_profile_that_has_everything_asked_is_suitable() -> None:
    found = match(
        degree=Degree.BACHELORS, min_years=12, certificates=(("PMP", "PRINCE2"),)
    )
    assert found.met
    assert found.suitable == ("PM-1",)


@pytest.mark.usefixtures("pm")
@pytest.mark.parametrize(
    ("asked", "gap"),
    [
        ({"degree": Degree.MASTERS}, Gap(Criterion.DEGREE, "masters", "bachelors")),
        ({"min_years": 13}, Gap(Criterion.YEARS, "13", "12")),
        (
            {"certificates": (("PMP",), ("prince 2",))},
            Gap(Criterion.CERTIFICATE, "prince 2", "no"),
        ),
        (
            {"certificates": (("PRINCE2", "TOGAF"),)},
            Gap(Criterion.CERTIFICATE, "PRINCE2 or TOGAF", None),
        ),
    ],
)
def test_each_thing_that_is_short_is_a_gap(asked: dict[str, Any], gap: Gap) -> None:
    found = match(**asked)
    assert not found.met
    assert [(fit.code, fit.gaps) for fit in found.fits] == [("PM-1", (gap,))]


@pytest.mark.usefixtures("pm")
def test_another_role_is_not_matched() -> None:
    found = match("Solution Architect")
    assert found.fits == ()
    assert not found.met


def test_what_is_not_recorded_is_not_taken_as_met() -> None:
    nothing: dict[str, Any] = {"highest_degree": None, "years_experience": None}
    add("PM-1", "Project Manager", available=None, **nothing)
    [fit] = match(degree=Degree.DIPLOMA, min_years=1, certificates=(("PMP",),)).fits
    assert [(gap.criterion, gap.has) for gap in fit.gaps] == [
        (Criterion.DEGREE, None),
        (Criterion.YEARS, None),
        (Criterion.CERTIFICATE, None),
        (Criterion.AVAILABLE, None),
    ]


def test_not_available_does_not_count_and_retired_is_not_shown() -> None:
    add("QA-1", "QA / Test Lead", available=False)
    add("QA-2", "QA / Test Lead", active=False)
    found = match("Quality Assurance Lead")
    assert not found.met
    [fit] = found.fits
    assert (fit.code, fit.gaps) == ("QA-1", (Gap(Criterion.AVAILABLE, "yes", "no"),))


def test_a_number_of_people_needs_that_many_profiles_and_the_best_come_first() -> None:
    add("DEV-1", "Software Developer", years_experience=2)
    add("DEV-2", "Lead Developer")
    found = match("Software Developer(s)", count=2, min_years=5)
    assert [fit.code for fit in found.fits] == ["DEV-2", "DEV-1"]
    assert not found.met
    add("DEV-3", "Mobile Application Developer")
    assert match("Software Developer(s)", count=2, min_years=5).met


@pytest.mark.usefixtures("pm")
def test_a_need_without_a_role_takes_anybody() -> None:
    assert match(None, min_years=3).suitable == ("PM-1",)


@pytest.mark.parametrize(
    ("ours", "asked", "fits"),
    [
        # As tenders write them.
        ("Project Manager", "Project Manager/Team Leader", True),
        ("Project Manager", "Project Manager - ICT", True),
        ("Solution Architect", "Solution/Enterprise Architect", True),
        ("Solution Architect", "Team Leader / Solution Architect", True),
        ("Solution Architect", "Solution Architecture Lead", True),
        ("Lead Developer", "Lead Backend Developer", True),
        ("Lead Developer", "Development Lead", True),
        ("QA / Test Lead", "Quality Assurance/Test Engineer", True),
        ("DevOps Engineer", "DevOps/Platform Engineer", True),
        ("DevOps Engineer", "Infrastructure Lead", True),
        ("Security Specialist", "Cybersecurity/PKI Expert", True),
        ("UI/UX Designer", "UI/UX & Accessibility Designer", True),
        ("Business Analyst", "Business Analyst / Product Lead", True),
        ("Database Administrator", "Database / Data Architect (AI/ML)", True),
        ("DevOps and Security Engineer", "DevOps & Security Engineer", True),
        # A role nobody listed needs the same words.
        ("Functional Consultant", "functional  consultant", True),
        ("Functional Consultant", "Change Management Expert", False),
        # Near, but another job.
        ("Solution Architect", "Identity and Access Management Architect", False),
        ("DevOps Engineer", "DevOps & Security Engineer", False),
        ("QA / Test Lead", "Training and Change Management Expert", False),
        ("Business Analyst", "Project Manager", False),
        ("Lead Developer", "Business Development Manager", False),
    ],
)
def test_roles_are_compared_by_the_job_and_not_the_wording(
    ours: str, asked: str, fits: bool
) -> None:
    add("X-1", ours)
    assert match(asked).met is fits


def test_a_profile_without_a_role_fits_no_role() -> None:
    StaffProfile.objects.create(code="X-1")
    assert match().fits == ()


def test_several_needs_are_answered_in_their_order() -> None:
    add("PM-1", "Project Manager")
    needs = [KeyStaffNeed(role="QA Lead"), KeyStaffNeed(role="Project Manager")]
    assert [found.met for found in match_key_staff(needs)] == [False, True]
