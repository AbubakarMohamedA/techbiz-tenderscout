"""Matches a tender's requirements, gives the verdict and stores both (§7, §11.1, §11.2)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from tenderscout import audit
from tenderscout.db.models import (
    EligibilityAssessment,
    RequirementMatch,
    Tender,
    TenderLot,
)
from tenderscout.eligibility.matching import Matched, Recorded, match_requirement
from tenderscout.eligibility.outcome import Days, Status
from tenderscout.eligibility.verdict import (
    ALL_LOTS,
    Case,
    Decision,
    decide,
    is_mandatory,
)
from tenderscout.facts import alert_dates

RULES = "rule:eligibility-1"  # `model_version`: no model decides


@dataclass(frozen=True)
class Examined:
    """A stored assessment, and what it rests on: the Estimated Score needs both (FR-030)."""

    tender: Tender
    assessment: EligibilityAssessment
    case: Case
    recorded: Recorded


def assess(tender_id: int) -> EligibilityAssessment:
    """Call after the triage (FR-074), and again when the requirements, the register, the staff
    profiles or the closing date have changed. The same answer again stores nothing."""
    return examine(tender_id).assessment


@transaction.atomic
def examine(tender_id: int) -> Examined:
    tender = Tender.objects.select_for_update().get(pk=tender_id)
    closing = alert_dates([tender_id]).get(tender_id)
    today = timezone.localdate()
    last_day = timezone.localdate(closing) if closing else today
    validity = tender.bid_validity_days
    days = Days(today, last_day, last_day + timedelta(validity) if validity else None)

    recorded = Recorded(days, tender.reserved_group)
    matches = [match_requirement(r, recorded) for r in _requirements(tender)]
    rules = settings.TENDERSCOUT_CONFIG.settings.verdict
    case = Case(
        matches,
        recorded.reservation(),
        days_left=(last_day - today).days if closing else None,
        lots=_lots(tender, matches),
        min_confidence=rules.needs_review_below_confidence,
    )
    return Examined(tender, _stored(tender, matches, decide(case)), case, recorded)


def _requirements(tender: Tender) -> Any:
    rows = tender.requirement_set.select_related("source_document")
    return rows.prefetch_related("sourcecitation_set__document").order_by("pk")


def _lots(tender: Tender, matches: Sequence[Matched]) -> frozenset[str]:
    named = {m.requirement.lot_no or ALL_LOTS for m in matches}
    listed = TenderLot.objects.filter(tender=tender).values_list("lot_no", flat=True)
    return frozenset((named | set(listed)) - {ALL_LOTS})


def _stored(
    tender: Tender, matches: Sequence[Matched], decision: Decision
) -> EligibilityAssessment:
    counted = [
        m.outcome.status
        for m in matches
        if is_mandatory(m) and m.outcome.status is not Status.NOT_APPLICABLE
    ]
    columns = {
        "verdict": decision.verdict.value,
        "mandatory_met": counted.count(Status.MET),
        "mandatory_total": len(counted),
        "summary": "\n".join(decision.reasons),
    }
    rows = [
        {
            "requirement_id": m.requirement.pk,
            "status": m.outcome.status.value,
            "evidence_compliance_key_id": m.outcome.key,
            "evidence_project_id": m.outcome.project_id,
            "explanation": m.outcome.text,
            "confidence": m.requirement.confidence,
        }
        for m in matches
    ]
    made = EligibilityAssessment.objects.filter(tender=tender, model_version=RULES)
    last = made.order_by("-id").first()
    if last and _same(last, columns, rows):
        return last
    assessment = EligibilityAssessment.objects.create(
        tender=tender, lot=ALL_LOTS, model_version=RULES, **columns
    )
    RequirementMatch.objects.bulk_create(
        RequirementMatch(assessment=assessment, **row) for row in rows
    )
    audit.record(
        audit.Action.DECISION,
        actor=audit.SYSTEM,
        entity="eligibility_assessment",
        entity_id=assessment.pk,
        tender_id=tender.pk,
        details={
            "decision": "verdict",
            "verdict": decision.verdict.value,
            "mandatory_met": columns["mandatory_met"],
            "mandatory_total": columns["mandatory_total"],
        },
    )
    return assessment


def _same(
    last: EligibilityAssessment, columns: dict[str, Any], rows: list[dict[str, Any]]
) -> bool:
    if any(getattr(last, name) != value for name, value in columns.items()):
        return False
    stored = RequirementMatch.objects.filter(assessment=last).order_by("id")
    names = rows[0].keys() if rows else ["requirement_id"]
    return list(stored.values(*names)) == rows
