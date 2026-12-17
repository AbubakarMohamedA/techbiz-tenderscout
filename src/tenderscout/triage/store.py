"""The triage in the database: the §7.1 columns of `tender`, a DECISION audit row whenever the
triage changes, and the short digest of the tenders kept out of the main queue (§9.3.1).

Nothing is deleted or hidden: a triaged-out tender keeps its row, status and document chunks, so
search finds it as before."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from django.db import transaction
from django.db.models import Q

from tenderscout import audit
from tenderscout.db.models import AuditLog, Requirement, Tender, TenderLot
from tenderscout.methods.store import tender_passages
from tenderscout.triage.decide import LOCKED, Triage, TriageInput, triage
from tenderscout.triage.reserved import RequirementLine

DECISION = "triage"


@dataclass(frozen=True)
class DigestLine:
    tender_id: int
    title: str
    reason: str
    notes: tuple[str, ...] = ()  # low priority: "Confirm the method: ..."


def triage_tender(tender_id: int) -> Triage:
    """Call after the method label (FR-021) and the requirements (FR-020), and again when the
    documents change."""
    with transaction.atomic():
        tender = Tender.objects.select_for_update().get(pk=tender_id)
        result = triage(_input(tender))
        reserved = result.reservation
        tender.work_type = result.work.work_type
        tender.nothing_to_build = result.nothing_to_build
        tender.named_supplier = result.named_supplier
        tender.reserved_group = reserved.group if reserved else None
        tender.reserved_basis = reserved.basis if reserved else None
        tender.save(
            update_fields=[
                "work_type",
                "nothing_to_build",
                "named_supplier",
                "reserved_group",
                "reserved_basis",
            ]
        )
        details = _details(result)
        if details != _last_details(tender_id):
            audit.record(
                audit.Action.DECISION,
                actor=audit.SYSTEM,
                entity="tender",
                entity_id=tender_id,
                tender_id=tender_id,
                details=details,
            )
    return result


def in_main_queue(tender: Tender) -> bool:
    """Whether the tender gets the full pipeline (verdict, draft, e-mail): not triaged out."""
    return not tender.nothing_to_build and tender.method_code not in _locked_codes()


def digest() -> list[DigestLine]:
    """Every open tender kept out of the main queue, with its reason, oldest first."""
    tenders = Tender.objects.filter(
        Q(nothing_to_build=True) | Q(method_code__in=_locked_codes()), status="OPEN"
    ).order_by("first_seen_at", "id")
    lines = []
    for tender in tenders:
        details = _last_details(tender.pk) or {}
        reason = details.get("reason") or "Not in the main queue."
        lines.append(
            DigestLine(tender.pk, tender.title, reason, tuple(details.get("notes", ())))
        )
    return lines


def triage_notes(tender_id: int) -> tuple[str, ...]:
    """What a person should check, such as "Confirm the method: ...", for the e-mail (FR-032)."""
    return tuple((_last_details(tender_id) or {}).get("notes", ()))


def _input(tender: Tender) -> TriageInput:
    lots = TenderLot.objects.filter(tender=tender).order_by("lot_no")
    return TriageInput(
        title=tender.title,
        method_code=tender.method_code,
        parts=[lot.title for lot in lots],
        passages=list(tender_passages(tender.pk)),
        requirements=list(_requirements(tender.pk)),
        agpo_field=tender.is_agpo,
        agpo_field_group=tender.agpo_group,
        category=tender.category,
    )


def _requirements(tender_id: int) -> Iterator[RequirementLine]:
    for row in Requirement.objects.filter(tender_id=tender_id).order_by("id"):
        yield RequirementLine(
            row.stage, row.requirement_type, row.text, row.source_snippet
        )


def _locked_codes() -> list[str]:
    from django.conf import settings

    methods = settings.TENDERSCOUT_CONFIG.methods.methods
    return [code for code, method in methods.items() if method.handling == LOCKED]


def _details(result: Triage) -> dict[str, Any]:
    work = result.work
    reserved = result.reservation
    return {
        "decision": DECISION,
        "work_type": work.work_type,
        "others": [{"name": s.name, "work_type": s.work_type} for s in work.others],
        "nothing_to_build": result.nothing_to_build,
        "to_digest": result.to_digest,
        "reason": result.reason,
        "named_supplier": result.named_supplier,
        "reserved_group": reserved.group if reserved else None,
        "reserved_basis": reserved.basis if reserved else None,
        "notes": [note.text for note in result.notes],
    }


def _last_details(tender_id: int) -> dict[str, Any] | None:
    row = (
        AuditLog.objects.filter(
            action=audit.Action.DECISION.value,
            entity="tender",
            entity_id=str(tender_id),
            details__decision=DECISION,
        )
        .order_by("-id")
        .first()
    )
    if row is None:
        return None
    return {k: v for k, v in row.details.items() if k != "tender_id"}
