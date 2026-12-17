"""The tender's method label in the database: `tender.method_code` and `is_invitation_only` (§7),
and a DECISION audit row with the note whenever the label or its reason changes."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from django.db import transaction

from tenderscout import audit
from tenderscout.db.models import AuditLog, DocChunk, Tender
from tenderscout.facts import source_kind
from tenderscout.methods.cues import Passage
from tenderscout.methods.identify import MethodDecision, identify


def label_tender(tender_id: int) -> MethodDecision:
    """Call after the tender's documents are processed (FR-019), and again when they change.
    When no method is found, what was stored stays."""
    with transaction.atomic():
        tender = Tender.objects.select_for_update().get(pk=tender_id)
        decision = identify(tender.method, tender_passages(tender_id))
        if decision.code is not None:
            tender.method_code = decision.code
            tender.is_invitation_only = decision.invitation_only
            tender.save(update_fields=["method_code", "is_invitation_only"])
        details = _details(decision)
        if details != _last_details(tender_id):
            audit.record(
                audit.Action.DECISION,
                actor=audit.SYSTEM,
                entity="tender",
                entity_id=tender_id,
                tender_id=tender_id,
                details=details,
            )
    return decision


def tender_passages(tender_id: int) -> Iterator[Passage]:
    chunks = (
        DocChunk.objects.filter(document__tender_id=tender_id)
        .select_related("document")
        .order_by("document_id", "page_from", "id")
    )
    for chunk in chunks:
        source = source_kind(
            chunk.document, section=chunk.section, page=chunk.page_from
        )
        yield Passage(
            chunk.text, source, page=chunk.page_from, document_id=chunk.document_id
        )


def method_note(tender_id: int) -> str | None:
    """Why the label is not simply the portal's, for the e-mail (FR-032)."""
    note = (_last_details(tender_id) or {}).get("note")
    return str(note) if note else None


def _details(decision: MethodDecision) -> dict[str, Any]:
    cue = decision.cue
    quote = cue and {
        "document_id": cue.document_id,
        "page": cue.page,
        "snippet": cue.quote,
    }
    return {
        "decision": "method",
        "method_code": decision.code,
        "label": decision.label,
        "by": decision.by,
        "field": decision.field,
        "act_now": decision.act_now,
        "note": decision.note,
        "quote": quote,
    }


def _last_details(tender_id: int) -> dict[str, Any] | None:
    row = (
        AuditLog.objects.filter(
            action=audit.Action.DECISION.value,
            entity="tender",
            entity_id=str(tender_id),
            details__decision="method",
        )
        .order_by("-id")
        .first()
    )
    if row is None:
        return None
    return {k: v for k, v in row.details.items() if k != "tender_id"}
