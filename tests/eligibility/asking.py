"""Made-up tenders and answers for the eligibility tests (FR-029)."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

from django.utils import timezone

from tenderscout.db.models import (
    ComplianceItem,
    EligibilityAssessment,
    RequirementMatch,
    StaffProfile,
)
from tests.catalogue.tenders import Asked, learned

DAYS_LEFT = 20
TAX: dict[str, Any] = {
    "text": "Copy of valid Tax Compliance Certificate",
    "requirement_type": "TAX_COMPLIANCE",
    "code": "MR4",
}
PERMIT: dict[str, Any] = {
    "text": "Valid single business permit",
    "requirement_type": "SINGLE_BUSINESS_PERMIT",
}
TURNOVER: dict[str, Any] = {
    "text": "Minimum average annual turnover of KES 195,000,000",
    "requirement_type": "FINANCIAL_CAPACITY",
    "normalised": {"min_value_kes": 195000000},
    "code": "MR9",
}


def in_days(days: int) -> date:
    return timezone.localdate() + timedelta(days=days)


def asking(*asked: Asked, confidence: float = 0.95, **tender: Any) -> Any:
    """An open tender closing in 20 days, with these requirements, read with this confidence."""
    closing = timezone.make_aware(datetime.combine(in_days(DAYS_LEFT), time(11, 0)))
    rows = [{"text": one} if isinstance(one, str) else one for one in asked]
    return learned(
        *[{"confidence": confidence} | row for row in rows],
        status=None,
        **({"closing_at": closing} | tender),
    )


def answer(key: str, held: bool | None = True, **values: Any) -> None:
    """Our answer in the register; what is not given is empty."""
    empty = {
        "number_value": None,
        "text_value": None,
        "issued_on": None,
        "valid_until": None,
    }
    ComplianceItem.objects.update_or_create(
        key=key, defaults={"held": held} | empty | values
    )


def profile(code: str, role: str, **values: Any) -> None:
    defaults = {"highest_degree": "bachelors", "years_experience": 8}
    StaffProfile.objects.create(code=code, role=role, **(defaults | values))


def the_match(assessment: EligibilityAssessment) -> RequirementMatch:
    return RequirementMatch.objects.get(assessment=assessment)
