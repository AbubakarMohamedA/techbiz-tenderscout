"""Make the versions of the method checklists, and announce what joins or leaves (§15.10.1).

Version 1 of each method comes from the 21 analysed tenders. A rebuild counts every learned tender
too and makes a new version of every checklist; older versions are kept.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from django.db import transaction
from django.db.models import Max

from tenderscout.catalogue.counting import CountedTender
from tenderscout.catalogue.learned import count_tender, identities, learned_rows
from tenderscout.catalogue.show import frequency_text
from tenderscout.catalogue.store import RECIPIENTS, add_to_register
from tenderscout.checklists.counting import (
    Built,
    ItemDef,
    build,
    learned_items,
    sample_items,
    sample_tenders,
)
from tenderscout.checklists.show import tenders_text
from tenderscout.db.models import (
    CatalogueVersion,
    MethodChecklistItem,
    MethodChecklistVersion,
    Notification,
    SourceCitation,
)

CHANGES = "checklist_changes"

# method -> item key -> (tier, standard wording)
type Tiers = dict[str, dict[str, tuple[str, str | None]]]


@transaction.atomic
def load_sample() -> list[MethodChecklistVersion]:
    """Version 1 of every method of the sample. Does nothing when there are checklists already.
    Returns the newest version of each method."""
    if not MethodChecklistVersion.objects.select_for_update().exists():
        _make(build(sample_tenders(set(), set()), sample_items()))
    return newest_versions()


@transaction.atomic
def rebuild() -> list[MethodChecklistVersion]:
    """Count again with every learned tender, as new versions. Without one, nothing changes."""
    load_sample()
    found = list(learned_rows())
    if not found:
        return newest_versions()
    learned = [count_tender(tender) for tender in found]
    tenders = learned + sample_tenders(*identities(found))
    items: Sequence[ItemDef] = sample_items() + learned_items(learned)
    before = _tiers()
    built = build(tenders, items)
    _make(built)
    _announce(before, built, items, tenders)
    return newest_versions()


def newest_versions() -> list[MethodChecklistVersion]:
    rows = MethodChecklistVersion.objects.order_by("method", "-version")
    return list(rows.distinct("method"))


def _make(built: dict[str, Built]) -> None:
    numbers = dict(
        MethodChecklistVersion.objects.values("method")
        .annotate(last=Max("version"))
        .values_list("method", "last")
    )
    catalogue = CatalogueVersion.objects.aggregate(last=Max("version"))["last"]
    add_to_register({row.key for one in built.values() for row in one.rows})
    citations = _citation_ids(built)
    for method, one in built.items():
        number = numbers.get(method, 0) + 1
        _version(method, number, one, catalogue)
        MethodChecklistItem.objects.bulk_create(
            MethodChecklistItem(
                method=method,
                version=number,
                item_key_id=row.key,
                stage=row.stage,
                level=row.level,
                tier=row.tier,
                standard_wording=row.wording,
                usual_threshold=row.threshold,
                frequency_count=row.count,
                sample_size=row.of,
                example_citation_ids=[
                    citations[c["requirement_id"]]
                    for c in row.examples
                    if c.get("requirement_id") in citations
                ],
            )
            for row in one.rows
        )


def _version(method: str, number: int, one: Built, catalogue: int | None) -> None:
    sample = [t for t in one.tenders if not t.learned]
    learned = [t for t in one.tenders if t.learned]
    MethodChecklistVersion.objects.create(
        method=method,
        version=number,
        sample_count=len(sample),
        sample_checked=sum(t.checked for t in sample),
        learned_count=len(learned),
        learned_checked=sum(t.checked for t in learned),
        catalogue_version=catalogue,
        questions={row.key: row.question for row in one.rows if row.question},
        examples={row.key: row.examples for row in one.rows},
    )


def _citation_ids(built: dict[str, Built]) -> dict[int, int]:
    """The `source_citation` row of each learned example: the first that was found."""
    requirements = {
        c["requirement_id"]
        for one in built.values()
        for row in one.rows
        for c in row.examples
        if c.get("requirement_id")
    }
    found = (
        SourceCitation.objects.filter(requirement_id__in=requirements)
        .exclude(match="NOT_FOUND")
        .order_by("-pk")
        .values_list("requirement_id", "pk")
    )
    return dict(found)  # the lowest pk wins, as it comes last


# Announcements --------------------------------------------------------------------------------


def _tiers() -> Tiers:
    tiers: Tiers = {}
    for version in newest_versions():
        rows = MethodChecklistItem.objects.filter(
            method=version.method, version=version.version
        )
        tiers[version.method] = {
            row.item_key_id: (row.tier, row.standard_wording) for row in rows
        }
    return tiers


def _announce(
    before: Tiers,
    built: dict[str, Built],
    items: Sequence[ItemDef],
    tenders: Sequence[CountedTender],
) -> None:
    """One message with every item that joined, left or changed tier. The rows wait as PENDING for
    the Telegram (FR-043) and e-mail (FR-032) senders."""
    by_key = {item.key: item for item in items}
    lines: list[str] = []
    changes: list[dict[str, Any]] = []
    for method, one in built.items():
        if method not in before:
            lines.append(
                f"New: a {method} checklist, from {tenders_text(len(one.tenders))}."
            )
            continue
        now = {row.key: row.tier for row in one.rows}
        old = {key: tier for key, (tier, _) in before[method].items()}
        for key in sorted(old.keys() | now.keys()):
            if old.get(key) == now.get(key):
                continue
            name = _name(by_key.get(key), before[method].get(key), key)
            count, of = _count(key, by_key.get(key), one.tenders)
            seen = (
                f"{name} now appears in {frequency_text(count, of)} {method} tenders: "
            )
            lines.append(seen + _what(method, old.get(key), now.get(key)))
            changes.append(
                {"method": method, "key": key, "old": old.get(key), "new": now.get(key)}
            )
    if not lines:
        return
    payload = {"text": "\n".join(lines), "changes": changes}
    Notification.objects.bulk_create(
        Notification(
            channel=channel,
            recipient=recipient,
            template=CHANGES,
            payload=payload,
            status="PENDING",
        )
        for channel, recipient in RECIPIENTS
    )


def _name(item: ItemDef | None, before: tuple[str, str | None] | None, key: str) -> str:
    return (item and item.wording) or (before and before[1]) or key


def _count(
    key: str, item: ItemDef | None, tenders: Sequence[CountedTender]
) -> tuple[int, int]:
    searched = item.searched(tenders) if item else []
    return sum(key in t.asks for t in searched), len(searched)


def _what(method: str, old: str | None, new: str | None) -> str:
    if old is None:
        return f"added to the {method} checklist as {str(new).title()}."
    if new is None:
        return f"removed from the {method} checklist."
    return f"moved from {old.title()} to {new.title()} in the {method} checklist."
