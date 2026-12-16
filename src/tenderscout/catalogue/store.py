"""Make the versions of the catalogue, and keep what people filled in (§15.5).

Our answers are in the Compliance Register; a new version never changes them. A lead time filled in
by a person is copied from version to version.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import timedelta
from typing import Any

from django.db import transaction
from django.utils import timezone

from tenderscout.audit import SYSTEM, Action, record, save_register_row
from tenderscout.catalogue.counting import CountedTender, rows, sample_tenders
from tenderscout.catalogue.definitions import definitions
from tenderscout.catalogue.learned import count_tender, identities, learned_rows
from tenderscout.db.models import (
    CatalogueItem,
    CatalogueVersion,
    ComplianceItem,
    Notification,
)

NEW_ITEMS = "catalogue_new_items"
ALERT_FROM, ALERT_DAYS = 3, 31  # "in 3 or more tenders in a month"
RECIPIENTS = (("telegram", "OWNER"), ("email", "COMPLIANCE_OFFICER"))


@transaction.atomic
def load_sample() -> CatalogueVersion:
    """Version 1, from the 21 analysed tenders. Does nothing when there is a version already.
    Returns the newest version, locked until the end of the transaction."""
    return _newest() or _make(1, sample_tenders(set(), set()), {})


@transaction.atomic
def refresh() -> CatalogueVersion:
    """Count again with every learned tender, as a new version. Without one, nothing changes."""
    newest = load_sample()
    found = list(learned_rows())
    if not found:
        return newest
    learned = [count_tender(tender) for tender in found]
    kept = newest.catalogueitem_set.exclude(lead_time_by=None)
    filled_in = {row.key: (row.lead_time, row.lead_time_by) for row in kept}
    tenders = learned + sample_tenders(*identities(found))
    version = _make(newest.version + 1, tenders, filled_in)
    _tell_new_items(version, learned)
    return version


@transaction.atomic
def set_lead_time(key: str, text: str, *, by: str) -> None:
    """The usual lead time, as the Compliance Officer knows it. `by` is a role, never a name."""
    if not text.strip() or not by.strip():
        raise ValueError("a lead time needs a text, and the role that gives it")
    newest = _newest()
    row = newest.catalogueitem_set.filter(key=key).first() if newest else None
    if row is None:
        raise ValueError(f"no item {key} in the catalogue")
    old = row.lead_time
    row.lead_time, row.lead_time_by = text.strip(), by.strip()
    row.save(update_fields=["lead_time", "lead_time_by"])
    record(
        Action.REGISTER_CHANGE,
        actor=row.lead_time_by,
        entity="catalogue_item",
        entity_id=key,
        details={"changes": {"lead_time": {"old": old, "new": row.lead_time}}},
    )


def _newest() -> CatalogueVersion | None:
    return CatalogueVersion.objects.select_for_update().order_by("-version").first()


def _make(
    number: int,
    tenders: Sequence[CountedTender],
    filled_in: dict[str, tuple[str | None, str | None]],
) -> CatalogueVersion:
    sample = [t for t in tenders if not t.learned]
    learned = [t for t in tenders if t.learned]
    version = CatalogueVersion.objects.create(
        version=number,
        sample_count=len(sample),
        sample_checked=sum(t.checked for t in sample),
        learned_count=len(learned),
        learned_checked=sum(t.checked for t in learned),
        unmatched_count=sum(t.unmatched for t in learned),
    )
    columns = rows(tenders)
    _add_to_register({c["compliance_key_id"] for c in columns} - {None})
    for values in columns:
        if values["key"] in filled_in:
            values["lead_time"], values["lead_time_by"] = filled_in[values["key"]]
    CatalogueItem.objects.bulk_create(
        CatalogueItem(version=version, **values) for values in columns
    )
    return version


def _add_to_register(keys: set[str]) -> None:
    """New items get a register row, unknown until someone answers (§15.10.2)."""
    known = ComplianceItem.objects.filter(pk__in=keys).values_list("pk", flat=True)
    for key in sorted(keys - set(known)):
        save_register_row(ComplianceItem(key=key, updated_by=SYSTEM), actor=SYSTEM)


def _tell_new_items(version: CatalogueVersion, learned: list[CountedTender]) -> None:
    """One message about the items that are new since the sample and now common, each told once.
    The rows wait as PENDING for the Telegram (FR-043) and e-mail (FR-032) senders."""
    since = timezone.now() - timedelta(days=ALERT_DAYS)
    recent = [t for t in learned if t.learned_at and t.learned_at >= since]
    earlier = Notification.objects.filter(template=NEW_ITEMS)
    told = {key for row in earlier for key in row.payload["keys"]}
    told |= {item.key for item in definitions().items}
    counts: dict[str, int] = {}
    names: list[str] = []
    for row in version.catalogueitem_set.exclude(key__in=told).order_by("key"):
        count = sum(row.key in t.asks for t in recent)
        if count >= ALERT_FROM:
            counts[row.key] = count
            names.append(f"{row.item} ({count} tenders)")
    if not counts:
        return
    payload: dict[str, Any] = {
        "text": f"New in the Compliance Catalogue this month: {', '.join(names)}.",
        "keys": list(counts),
        "version": version.version,
    }
    Notification.objects.bulk_create(
        Notification(
            channel=channel,
            recipient=recipient,
            template=NEW_ITEMS,
            payload=payload,
            status="PENDING",
        )
        for channel, recipient in RECIPIENTS
    )
