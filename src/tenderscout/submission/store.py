"""The submission record in the database: `tender.submission_method` and `submission_venue` (§7), the
whole record with its citations in a DECISION audit row and in the training record (§8.3.4)."""

from __future__ import annotations

from collections import Counter
from typing import Any

from django.db import transaction
from django.db.models import F

from tenderscout import audit
from tenderscout.db.models import (
    AuditLog,
    Document,
    Tender,
    TenderSource,
    TrainingRecord,
)
from tenderscout.documents.packs import DocType, Origin
from tenderscout.facts import alert_dates
from tenderscout.methods.store import tender_passages
from tenderscout.submission.box import BoxLine, channel_warning, how_to_submit
from tenderscout.submission.read import egp_form, read_submission
from tenderscout.submission.types import Channel, EgpForm, PortalInfo, Submission, Usual

# An entity's usual channel: the one most of its last tenders used, if it has enough of them.
USUAL_LAST = 20
USUAL_MIN = 3


def record_submission(tender_id: int) -> Submission:
    """Call after the tender's documents are processed (FR-019), and again when they change. When
    no channel is found, what was stored stays."""
    with transaction.atomic():
        tender = Tender.objects.select_for_update().get(pk=tender_id)
        found = read_tender(tender)
        if found.channel is not None:
            tender.submission_method = found.channel.value
            tender.submission_venue = found.venue.value if found.venue else None
            tender.save(update_fields=["submission_method", "submission_venue"])
        details = found.as_json()
        TrainingRecord.objects.filter(pk=tender_id).update(submission=details)
        if details != _last_details(tender_id):
            audit.record(
                audit.Action.DECISION,
                actor=audit.SYSTEM,
                entity="tender",
                entity_id=tender_id,
                tender_id=tender_id,
                details=details,
            )
    return found


def how_to_submit_box(tender_id: int) -> list[BoxLine]:
    """The box of the tender email (FR-032), with the alert date as deadline (ADR 0016)."""
    tender = Tender.objects.get(pk=tender_id)
    found = read_tender(tender)
    return how_to_submit(
        found,
        closing_at=alert_dates([tender_id]).get(tender_id),
        tender_ref=tender.tender_ref,
        title=tender.title,
    )


def read_tender(tender: Tender) -> Submission:
    found = read_submission(
        tender_passages(tender.pk), portal=_portal(tender), forms=_forms(tender)
    )
    if tender.pe_id is not None and tender.pe is not None:
        usual = usual_channel(tender.pe_id, exclude_tender_id=tender.pk)
        found.warning = channel_warning(found.channel, usual, entity=tender.pe.name)
    return found


def usual_channel(
    pe_id: int | None, *, exclude_tender_id: int | None = None
) -> Usual | None:
    """The channel most of the entity's last tenders used, if it has at least `USUAL_MIN` with a
    known channel and one channel holds more than half of them."""
    if pe_id is None:
        return None
    others = Tender.objects.filter(pe_id=pe_id, submission_method__in=list(Channel))
    if exclude_tender_id is not None:
        others = others.exclude(pk=exclude_tender_id)
    rows = others.order_by(F("published_at").desc(nulls_last=True), "-id").values_list(
        "submission_method", flat=True
    )[:USUAL_LAST]
    counts = Counter(rows)
    of = sum(counts.values())
    if of < USUAL_MIN:
        return None
    channel, tenders = counts.most_common(1)[0]
    if tenders * 2 <= of:
        return None
    return Usual(Channel(channel), tenders, of)


def _portal(tender: Tender) -> PortalInfo:
    sources = list(TenderSource.objects.filter(tender=tender).order_by("id"))
    generated = Document.objects.filter(tender=tender, origin=Origin.EGP_GENERATED)
    on_egp = any(s.portal == "EGP" for s in sources) or generated.exists()
    ppip: dict[str, Any] = next(
        (s.raw_json or {} for s in sources if s.portal == "PPIP"), {}
    )
    methods = tuple(
        str(m.get("code") or "") for m in ppip.get("submission_methods") or []
    )
    venue = ppip.get("venue")
    return PortalInfo(
        "EGP" if on_egp else ("PPIP" if ppip else None),
        methods,
        venue if isinstance(venue, str) else None,
    )


def _forms(tender: Tender) -> list[EgpForm]:
    rows = (
        Document.objects.filter(tender=tender, origin=Origin.EGP_GENERATED)
        .exclude(doc_type=DocType.TENDER_DOCUMENT)
        .exclude(pack_path__isnull=True)
        .order_by("id")
    )
    forms = [egp_form(row.pack_path, row.form_title, row.pk) for row in rows]
    return [form for form in forms if form.envelope is not None]


def _last_details(tender_id: int) -> dict[str, Any] | None:
    row = (
        AuditLog.objects.filter(
            action=audit.Action.DECISION.value,
            entity="tender",
            entity_id=str(tender_id),
            details__decision="submission",
        )
        .order_by("-id")
        .first()
    )
    if row is None:
        return None
    return {k: v for k, v in row.details.items() if k != "tender_id"}
