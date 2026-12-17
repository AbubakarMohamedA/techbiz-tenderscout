"""Similar projects and client references against the portfolio (§11.1).

A project counts when its recorded value, dates and papers fit. Whether it is similar enough is for
a person: the bot only names the most similar ones first. Until FR-050 fills the portfolio there is
no evidence, which is a gap and never a refusal (§12.0).
"""

from __future__ import annotations

import calendar
from datetime import date

from django.db.models import QuerySet

from tenderscout.db.models import PortfolioProject
from tenderscout.eligibility.outcome import Days, Outcome, Status
from tenderscout.eligibility.register import Asks
from tenderscout.embeddings import embed_texts, nearest

NO_EVIDENCE = "Evidence not available: add before submission."


def match_projects(
    asks: Asks, days: Days, *, reference: bool, certificate: bool
) -> Outcome:
    """`reference`: each needs a client's reference; `certificate`: a completion certificate."""
    if not PortfolioProject.objects.exists():
        return Outcome(Status.UNKNOWN, f"Past projects: {NO_EVIDENCE}")
    count = max(int(asks.largest("count") or 1), 1)
    value = asks.largest("min_value_kes")
    if value and _never_reached(value) and "min_value_kes" not in asks.unconfirmed:
        text = f"No project of ours reached KES {value:,.0f}."
        return Outcome(Status.NOT_MET, text, hard=True)
    fitting = _fitting(asks, days, value, reference=reference, certificate=certificate)
    best = _most_similar(fitting, asks.text, count)
    names = "; ".join(project.name or f"project {project.pk}" for project in best)
    first = best[0].pk if best else None
    if len(best) >= count:
        text = f"Past projects: {names}. Check that they are similar enough."
        return Outcome(Status.MET, text, project_id=first)
    text = f"Past projects: {len(best)} of {count}" + (f" ({names})" if best else "")
    return Outcome(Status.PARTIAL, f"{text}. {NO_EVIDENCE}", project_id=first)


def count_fitting(
    asks: Asks, days: Days, *, reference: bool, certificate: bool
) -> int | None:
    """How many projects count, for a tender that gives points for each. None: no portfolio yet."""
    if not PortfolioProject.objects.exists():
        return None
    value = asks.largest("min_value_kes")
    return _fitting(
        asks, days, value, reference=reference, certificate=certificate
    ).count()


def _fitting(
    asks: Asks, days: Days, value: float | None, *, reference: bool, certificate: bool
) -> QuerySet[PortfolioProject]:
    """Completed before the tender closes, in the period, of the value and with the papers it
    asks for."""
    found = PortfolioProject.objects.filter(end_date__lte=days.closing)
    if reference:
        found = found.filter(has_reference=True)
    if certificate:
        found = found.filter(has_completion_cert=True)
    if years := asks.largest("within_years"):
        found = found.filter(end_date__gte=_years_before(days.closing, int(years)))
    return found.filter(contract_value_kes__gte=value) if value else found


def _never_reached(value: float) -> bool:
    """Every project has a recorded value, and all are lower."""
    projects = PortfolioProject.objects
    unknown = projects.filter(contract_value_kes__isnull=True).exists()
    return not unknown and not projects.filter(contract_value_kes__gte=value).exists()


def _most_similar(
    fitting: QuerySet[PortfolioProject], text: str, count: int
) -> list[PortfolioProject]:
    """Nearest in meaning first, then those without a vector, the newest first."""
    found: list[PortfolioProject] = []
    if fitting.filter(embedding__isnull=False).exists():
        [vector] = embed_texts([text])
        found = nearest(fitting, vector, limit=count)
    others = fitting.filter(embedding__isnull=True).order_by("-end_date", "pk")
    return [*found, *others[: count - len(found)]]


def _years_before(day: date, years: int) -> date:
    year = day.year - years
    return date(year, day.month, min(day.day, calendar.monthrange(year, day.month)[1]))
