"""Made-up tenders with a scoring table for the Estimated Score tests (FR-030)."""

from __future__ import annotations

from datetime import datetime, time
from decimal import Decimal
from typing import Any

from django.utils import timezone

from tenderscout.db.models import PortfolioProject, Requirement, SourceCitation
from tenderscout.eligibility import Estimate, estimate
from tenderscout.scoring import Criterion, ScoringTable
from tests.eligibility.asking import DAYS_LEFT, TAX, answer, in_days
from tests.scoring.tenders import ScoredTender

# T04 and T17 publish their points in this way; the words are shortened.
YEARS = "General experience of the firm in software development"
YEARS_BANDS = [
    {"if": "10+ years", "marks": 5},
    {"if": "8-9 years", "marks": 4},
    {"if": "6-7 years", "marks": 3},
    {"if": "5 years", "marks": 2},
    {"if": "less than 5 years", "marks": 0},
]
METHODOLOGY = "Methodology and work plan"
PROJECTS = "Similar projects completed: 5 marks for each project"
ISO = "Valid ISO 27001 certificate"


class Tender(ScoredTender):
    """Closes in 20 days and asks for a tax certificate, which we hold."""

    def __init__(self, *mandatory: dict[str, Any], **values: Any) -> None:
        closing = timezone.make_aware(datetime.combine(in_days(DAYS_LEFT), time(11, 0)))
        super().__init__(**({"closing_at": closing, "method_code": "RFP"} | values))
        answer("TAX_COMPLIANCE", valid_until=in_days(300))
        self.ask(*(mandatory or (TAX,)))

    def ask(self, *asked: dict[str, Any]) -> None:
        for page, columns in enumerate(asked, start=1):
            row = Requirement.objects.create(
                **({"tender": self.row, "stage": "MANDATORY", "confidence": 0.95})
                | columns
            )
            SourceCitation.objects.create(
                requirement=row,
                document=self.document("tender-document"),
                page=page,
                snippet=row.text,
                match="EXACT",
            )

    def scores(self, *criteria: Criterion, pass_mark: Any = None, **values: Any) -> Any:
        """Save one scoring table, and return the tender."""
        passes = None if pass_mark is None else self.passes(pass_mark)
        assert self.save(ScoringTable(criteria, pass_mark=passes, **values))
        return self

    def estimate(self) -> Estimate:
        [found] = estimate(self.id)
        return found


def only(tender: Tender, text: str, marks: Any = 10, **values: Any) -> Any:
    """How the one criterion of a table is marked."""
    tender.scores(tender.criterion(text, marks, **values))
    [mark] = tender.estimate().marks
    return mark


def points(found: Estimate) -> tuple[float, float, float]:
    """Certain, assumed and waiting, out of 100."""
    return float(found.certain), float(found.assumed), float(found.waiting)


def in_business(years: Any) -> None:
    answer("YEARS_IN_BUSINESS", None, number_value=Decimal(str(years)))


def project(**values: Any) -> None:
    defaults = {
        "name": f"Project {PortfolioProject.objects.count() + 1}",
        "end_date": in_days(-200),
        "has_reference": True,
        "has_completion_cert": True,
    }
    PortfolioProject.objects.create(**(defaults | values))
