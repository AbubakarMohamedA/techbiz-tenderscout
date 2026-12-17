"""How one criterion of a scoring table is marked (§11.9.1, step 2)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from tenderscout.db.models import (
    Requirement,
)
from tenderscout.eligibility.marking import Kind
from tests.eligibility.asking import TURNOVER, answer, in_days, profile
from tests.eligibility.scored import (
    ISO,
    METHODOLOGY,
    PROJECTS,
    Tender,
    only,
    project,
)

pytestmark = [pytest.mark.fr("FR-030"), pytest.mark.django_db]


def test_points_per_project_are_counted_up_to_the_maximum() -> None:
    for _ in range(2):
        project()
    assert only(Tender(), PROJECTS, 15).marks == 10
    for _ in range(3):
        project()
    assert only(Tender(), PROJECTS, 15).marks == 15


def test_projects_outside_the_period_or_without_the_paper_do_not_count() -> None:
    project()
    project(end_date=in_days(-365 * 7))
    project(has_completion_cert=False)
    text = (
        "Proof of completion of similar projects in the last five (5) years: copies of"
        " completion certificates (each certificate is 2.5mks)"
    )
    mark = only(Tender(), text, 10)
    assert (mark.kind, mark.marks) == (Kind.CERTAIN, Decimal("2.5"))


def test_without_a_portfolio_project_points_wait() -> None:
    mark = only(Tender(), PROJECTS, 15)
    assert (mark.kind, mark.marks) == (Kind.WAITING, 0)
    assert "Evidence not available" in mark.why


def test_the_grade_of_the_icta_accreditation_is_read_from_the_words() -> None:
    """T09 and T11 publish these points."""
    text = "ICT Authority Supplier Accreditation: ICTA Grade 1- 3 Marks, ICTA Grade 2-1 Marks"
    assert only(Tender(), text, 3).kind is Kind.WAITING
    for grade, expected in (("Grade 1", 3), ("ICTA-2", 1), ("ICTA 4", 0)):
        answer("ICTA_ACCREDITATION", text_value=grade, valid_until=in_days(300))
        mark = only(Tender(), text, 3)
        assert (mark.kind, mark.marks) == (Kind.CERTAIN, expected), grade
    answer("ICTA_ACCREDITATION", text_value=None, valid_until=in_days(300))
    assert only(Tender(), text, 3).kind is Kind.WAITING  # the grade is not recorded
    answer("ICTA_ACCREDITATION", False)
    mark = only(Tender(), text, 3)
    assert (mark.kind, mark.marks) == (Kind.CERTAIN, 0)


def test_audited_accounts_are_counted_per_year() -> None:
    text = "Certified audited financial reports for two years. Each report is 5mks"
    answer("AUDITED_ACCOUNTS_YEARS", None, number_value=1)
    assert only(Tender(), text, 10).marks == 5


def test_turnover_is_held_against_its_bands() -> None:
    bands = [{"if": "KES 100M and above", "marks": 10}, {"if": "KES 50M+", "marks": 5}]
    answer("TURNOVER_AVG_3Y", None, number_value=60000000)
    mark = only(Tender(), "Average annual turnover", 10, bands=bands)
    assert mark.marks == 5
    assert "60" not in mark.why  # our figure is never written down


def test_a_certificate_is_all_or_nothing() -> None:
    answer("ISO_27001", valid_until=in_days(300))
    assert only(Tender(), ISO).marks == 10
    answer("ISO_27001", False)
    mark = only(Tender(), ISO)
    assert (mark.kind, mark.marks) == (Kind.CERTAIN, 0)


def test_staff_years_are_held_against_the_bands() -> None:
    bands = [{"if": "10+ years", "marks": 10}, {"if": "5-9 years", "marks": 6}]
    assert only(Tender(), "Project Manager", bands=bands).kind is Kind.WAITING
    profile("PM-1", "Project Manager", years_experience=8)
    mark = only(Tender(), "Project Manager", bands=bands)
    assert (mark.kind, mark.marks) == (Kind.CERTAIN, 6)
    assert "PM-1" in mark.why
    assert only(Tender(), "Two technical staff", bands=bands).kind is Kind.WAITING


def test_staff_who_meet_what_is_asked_get_the_points() -> None:
    profile("PM-1", "Project Manager", years_experience=8)
    text = "Project Manager with a bachelor's degree and 5 years of experience"
    mark = only(Tender(), text)
    assert (mark.kind, mark.marks) == (Kind.CERTAIN, 10)
    mark = only(Tender(), text.replace("5 years", "15 years"))
    assert (mark.kind, mark.marks) == (Kind.CERTAIN, 0)


def test_evidence_without_published_points_is_assumed_not_certain() -> None:
    """ "Evidence of similar projects, 10 marks" does not say how many are enough."""
    project()
    mark = only(Tender(), "Evidence of similar projects delivered")
    assert (mark.kind, mark.marks) == (Kind.ASSUMED, 7)


def test_points_that_cannot_be_read_wait_for_a_person() -> None:
    """T11: the bot knows neither what a tier is nor which one is ours."""
    text = "Partnership with OEM: Tier 1 - 6 Marks Tier 2: 4 Marks Tier 3: 0 Marks"
    mark = only(Tender(), text, 6)
    assert (mark.kind, mark.marks) == (Kind.WAITING, 0)
    assert "by hand" in mark.why


def test_a_criterion_the_bot_does_not_know_waits() -> None:
    assert only(Tender(), "Colour of the cover").kind is Kind.WAITING


def test_what_the_system_must_do_is_assumed_until_it_can_be_compared() -> None:
    mark = only(Tender(), "Functional requirements as per Annex 1", 50)
    assert (mark.kind, mark.marks) == (Kind.ASSUMED, 35)


def test_the_tables_own_word_on_objective_decides() -> None:
    project()
    subjective = only(Tender(), PROJECTS, 15, is_objective=False)
    assert subjective.kind is Kind.ASSUMED
    assert only(Tender(), METHODOLOGY, is_objective=True).kind is Kind.WAITING


def test_a_linked_requirement_says_what_is_asked() -> None:
    tender = Tender()
    tender.ask(TURNOVER | {"stage": "TECHNICAL"})
    tender.scores(tender.criterion("Financial strength", 10))
    [table] = tender.tables()
    asked = Requirement.objects.get(tender=tender.row, stage="TECHNICAL")
    table.evaluationcriterion_set.update(requirement=asked)
    answer("TURNOVER_AVG_3Y", None, number_value=200000000)
    [mark] = tender.estimate().marks
    assert mark.kind is Kind.CERTAIN
    assert mark.marks == 10
