"""Saves a tender's requirements with their citations, replacing the ones read before."""

from __future__ import annotations

import logging
from collections.abc import Sequence

from django.db import transaction

from common.logging import log_event
from tenderscout.audit import SYSTEM, Action, record
from tenderscout.db.models import (
    EvaluationCriterion,
    Requirement,
    RequirementMatch,
    SourceCitation,
)
from tenderscout.extract.numbers import UNCONFIRMED
from tenderscout.extract.validate import Checked

logger = logging.getLogger("tenderscout.extract")


def save_requirements(
    tender_id: int,
    items: Sequence[Checked],
    *,
    notes: Sequence[str],
    tasks: Sequence[int],
) -> None:
    """Old requirements go, with the eligibility matches made from them (FR-029 makes them
    again); a scoring criterion keeps its row and loses the link."""
    with transaction.atomic():
        old = Requirement.objects.filter(tender_id=tender_id)
        EvaluationCriterion.objects.filter(requirement__in=old).update(requirement=None)
        RequirementMatch.objects.filter(requirement__in=old).delete()
        old.delete()
        for item in items:
            row = Requirement.objects.create(
                tender_id=tender_id,
                stage=item.stage,
                code=item.code,
                requirement_type=item.requirement_type,
                text=item.text,
                normalised=item.normalised,
                max_score=item.max_score,
                is_pass_fail=item.is_pass_fail,
                source_document_id=item.document_id,
                source_page=item.page,
                source_snippet=item.snippet,
                confidence=item.confidence,
                lot_no=item.lot_no,
            )
            SourceCitation.objects.create(
                requirement=row,
                document_id=item.document_id,
                page=item.page,
                snippet=item.snippet,
                match=item.match,
            )
        unverified = [_name(i) for i in items if not i.verified]
        loose = [_name(i) for i in items if UNCONFIRMED in i.normalised]
        record(
            Action.EXTRACTION,
            actor=SYSTEM,
            entity="requirement",
            entity_id=tender_id,
            tender_id=tender_id,
            details={
                "saved": len(items),
                "unverified": unverified,
                "unconfirmed_numbers": loose,
                "notes": list(notes),
                "llm_tasks": list(tasks),
            },
        )
    if unverified:
        log_event(
            logger,
            "extract.unverified",
            level=logging.WARNING,
            tender_id=tender_id,
            items=unverified,
        )


def _name(item: Checked) -> str:
    """How the audit names an item: its code. Never the document's words."""
    return item.code or f"({item.requirement_type}, p. {item.page})"


def is_verified(requirement: Requirement) -> bool:
    """The requirement's snippet was found on its page (EXACT or NEAR). Otherwise it is shown
    as [UNVERIFIED SOURCE — CHECK] (§13.5)."""
    citations = SourceCitation.objects.filter(requirement=requirement)
    return citations.exclude(match="NOT_FOUND").exists()
