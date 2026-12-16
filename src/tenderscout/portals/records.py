"""A listed tender becomes a `tender` row with its `tender_source` (§6.2.2 step 3, §7).

The portal's own key finds it again: PPIP's ocid, e-GP's Tender ID. A tender that came by
manual intake keeps its "added by hand" mark, and gets its Tender ID if it had none (FR-080).
A tender already recorded from the other portal gets a second `tender_source` row instead of a
new `tender` (§6.2.4, `dedup`). The portal that recorded it first keeps its values; the other
fills only what is missing. What changed since the last evaluation is `ledger`'s (FR-015).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from django.db import transaction
from django.utils import timezone

from tenderscout import audit
from tenderscout.db.models import ProcuringEntity, Tender, TenderSource
from tenderscout.portals import by_hand, dedup
from tenderscout.portals.types import TenderStub

NOTICE = "notice"  # in an e-GP record, next to "list"


def store_tender(stub: TenderStub) -> tuple[int, bool]:
    """The tender's row id, and whether the row is new."""
    fields: dict[str, Any] = {
        "title": stub.title,
        "tender_ref": stub.tender_ref,
        "tender_ref_normalised": dedup.normalise_ref(stub.tender_ref) or None,
        "pe": _entity(stub),
        "category": stub.category,
        "method": stub.method,
        "published_at": stub.published_at,
        "closing_at": stub.close_at,
    }
    # e-GP's list may not give these dates; a notice read earlier may have.
    for name in ("published_at", "closing_at"):
        if fields[name] is None:
            del fields[name]
    if stub.registration_call:
        fields["is_registration_call"] = True
    if stub.terminated:
        fields["status"] = "CANCELLED"
    with transaction.atomic():
        source = (
            TenderSource.objects.select_for_update()
            .filter(portal=stub.portal, portal_key=stub.portal_key)
            .first()
        ) or by_hand.waiting_for_id(stub.portal, stub.tender_ref)
        merged: dict[str, str] = {}
        created = False
        if source is None:
            twin = dedup.find_twin(stub, fields["pe"].pk)
            created = twin is None
            if twin is None:
                tender = Tender.objects.create(**fields)
            else:
                tender, how = twin
                merged = {"with": _first_portal(tender), "by": how}
                _update(tender, fields, only_gaps=True)
            source = TenderSource(
                tender=tender, portal=stub.portal, portal_key=stub.portal_key
            )
        else:
            tender = _tender_of(source)
            source.portal_key = stub.portal_key
            _update(tender, fields, only_gaps=_first_portal(tender) != stub.portal)
        mark = {"manual_mark": "kept"} if by_hand.is_marked(source) else {}
        source.raw_json = by_hand.with_mark(source, _with_notice(source, stub))
        source.portal_url = stub.url or source.portal_url
        source.last_seen_at = timezone.now()
        source.save()
        audit.record(
            audit.Action.CRAWL,
            actor=audit.SYSTEM,
            entity="tender",
            entity_id=tender.pk,
            tender_id=tender.pk,
            details={
                "portal": stub.portal,
                "portal_key": stub.portal_key,
                "new": created,
                **mark,
                **({"merged": merged} if merged else {}),
            },
        )
    return tender.pk, created


# Set from any portal: only ever sent when true.
_ANY_PORTAL = {"is_registration_call", "status"}


def _update(tender: Tender, fields: Mapping[str, Any], *, only_gaps: bool) -> None:
    """Write `fields` to the tender; with `only_gaps`, only where it has no value yet."""
    changed = [
        name
        for name, value in fields.items()
        if not only_gaps or name in _ANY_PORTAL or getattr(tender, name) in (None, "")
    ]
    for name in changed:
        setattr(tender, name, fields[name])
    if changed:
        tender.save(update_fields=changed)


def _first_portal(tender: Tender) -> str:
    """The portal that recorded the tender first."""
    first: str = (
        TenderSource.objects.filter(tender=tender)
        .order_by("first_seen_at", "pk")
        .values_list("portal", flat=True)[0]
    )
    return first


def _with_notice(source: TenderSource, stub: TenderStub) -> Mapping[str, Any]:
    """The new record. When it comes from e-GP's list, the notice read earlier stays."""
    notice = (source.raw_json or {}).get(NOTICE)
    if notice is None or NOTICE in stub.raw:
        return stub.raw
    return {**stub.raw, NOTICE: notice}


def _tender_of(source: TenderSource) -> Tender:
    tender: Tender | None = source.tender
    if tender is None:  # the column allows it; the bot never writes it
        raise ValueError(f"tender_source {source.pk} has no tender")
    return tender


def _entity(stub: TenderStub) -> ProcuringEntity:
    """By the portal's id for it, else by name."""
    if stub.pe_portal_id is not None and stub.portal == "PPIP":
        found = ProcuringEntity.objects.filter(ppip_pe_id=stub.pe_portal_id).first()
        if found is not None:
            return found
    entity, _ = ProcuringEntity.objects.get_or_create(
        name_normalised=" ".join(stub.pe_name.split()).upper(),
        defaults={"name": stub.pe_name.strip()},
    )
    if stub.portal == "PPIP" and entity.ppip_pe_id is None:
        entity.ppip_pe_id = stub.pe_portal_id
        entity.save(update_fields=["ppip_pe_id"])
    return entity
