"""Which items go into each method's checklist: Core from `checklist_core_pct`, Common from
`checklist_common_pct` of the method's tenders (§15.10.1). No database."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

from django.conf import settings

from common.app_config_models import Checklists
from tenderscout.catalogue.counting import (
    EXAMPLES,
    Asked,
    CountedTender,
    citation,
    threshold_counts,
)
from tenderscout.checklists.definitions import SampleItem, definitions

# A checklist of its own for these methods as soon as one tender is seen; for the others in
# `IF_ENOUGH`, from `min_examples_for_own_checklist`. Other methods get none (ADR 0019).
OWN = ("OPEN", "EOI", "RFP", "RFQ", "FRAMEWORK", "REGISTRATION")
IF_ENOUGH = ("TWO_STAGE", "RESTRICTED")
CORE, COMMON = "CORE", "COMMON"


@dataclass(frozen=True)
class ItemDef:
    key: str
    question: str | None
    stage: str
    level: str
    wording: str | None
    in_sample: bool  # the sample tenders were searched for it
    in_learned: bool  # the catalogue's rules find it in learned tenders
    stage_by_method: dict[str, str] = field(default_factory=dict)
    threshold: str | None = None

    def searched(self, tenders: Iterable[CountedTender]) -> list[CountedTender]:
        """The tenders that were searched for this item: only they count."""
        return [
            t for t in tenders if (self.in_learned if t.learned else self.in_sample)
        ]


@dataclass
class Row:
    """One item of one method's checklist."""

    method: str
    key: str
    tier: str
    stage: str
    level: str
    wording: str | None
    question: str | None
    count: int
    of: int
    threshold: dict[str, Any]
    examples: list[dict[str, Any]]


@dataclass
class Built:
    tenders: list[CountedTender]
    rows: list[Row]


def build(
    tenders: Sequence[CountedTender],
    items: Iterable[ItemDef],
    limits: Checklists | None = None,
) -> dict[str, Built]:
    """The checklist of every method that gets one. Give the learned tenders first, newest first:
    the examples are taken in that order."""
    limits = limits or settings.TENDERSCOUT_CONFIG.settings.checklists
    items = list(items)
    by_method: dict[str, list[CountedTender]] = {}
    for tender in tenders:
        if tender.method:
            by_method.setdefault(tender.method, []).append(tender)
    return {
        method: Built(of_method, _rows(method, of_method, items, limits))
        for method, of_method in by_method.items()
        if method in OWN
        or (
            method in IF_ENOUGH
            and len(of_method) >= limits.min_examples_for_own_checklist
        )
    }


def _rows(
    method: str, tenders: list[CountedTender], items: list[ItemDef], limits: Checklists
) -> list[Row]:
    rows = []
    for item in items:
        searched = item.searched(tenders)
        asked = [t.asks[item.key] for t in searched if item.key in t.asks]
        tier = _tier(len(asked), len(searched), limits)
        if tier:
            rows.append(_row(method, item, tier, asked, len(searched)))
    return rows


def _tier(count: int, of: int, limits: Checklists) -> str | None:
    if not count:
        return None
    if count * 100 >= limits.checklist_core_pct * of:
        return CORE
    if count * 100 >= limits.checklist_common_pct * of:
        return COMMON
    return None


def _row(method: str, item: ItemDef, tier: str, asked: list[Asked], of: int) -> Row:
    text = {"text": item.threshold} if item.threshold else {}
    learned = threshold_counts(asked)
    return Row(
        method=method,
        key=item.key,
        tier=tier,
        stage=item.stage_by_method.get(method, item.stage),
        level=item.level,
        wording=item.wording,
        question=item.question,
        count=len(asked),
        of=of,
        threshold=text | ({"learned": learned} if learned else {}),
        examples=[a.citation for a in asked if a.citation][:EXAMPLES],
    )


# The sample and the learned tenders -----------------------------------------------------------


def sample_items() -> list[ItemDef]:
    return [_definition(item) for item in definitions().items]


def _definition(item: SampleItem) -> ItemDef:
    return ItemDef(
        key=item.key,
        question=item.question,
        stage=item.stage,
        level=item.level,
        wording=item.wording,
        in_sample=True,
        in_learned=item.catalogue,
        stage_by_method=item.stage_by_method,
        threshold=item.threshold,
    )


def learned_items(learned: Iterable[CountedTender]) -> list[ItemDef]:
    """Items found in learned tenders that the sample does not have: counted over those only."""
    known = {item.key for item in definitions().items}
    stages: dict[str, str | None] = {}
    for tender in learned:
        for key, asked in tender.asks.items():
            if key not in known:
                stages[key] = stages.get(key) or asked.stage
    return [
        ItemDef(
            key=key,
            question=None,
            stage=stages[key] or "OTHER",
            level="FIRM",
            wording=key.replace("_", " ").capitalize(),
            in_sample=False,
            in_learned=True,
        )
        for key in sorted(stages)
    ]


def sample_tenders(
    learned_refs: set[str], learned_egp: set[str]
) -> list[CountedTender]:
    """The analysed tenders, without those the bot has learned itself since (as the catalogue)."""
    from tenderscout.portals.by_hand import normalise_ref

    defs = definitions()
    asks: dict[str, dict[str, Asked]] = {tid: {} for tid in defs.tenders}
    for item in defs.items:
        for tid in item.tenders:
            asks[tid][item.key] = Asked(citation=_cited(item, tid))
    return [
        CountedTender(
            method=tender.method,
            entity_type=tender.entity_type,
            checked=tender.checked,
            asks=asks[tid],
        )
        for tid, tender in defs.tenders.items()
        if normalise_ref(tender.reference) not in learned_refs
        and tender.egp_id not in learned_egp
    ]


def _cited(item: SampleItem, tid: str) -> dict[str, Any] | None:
    cited = next((c for c in item.citations if c.tender == tid), None)
    if cited is None:
        return None
    document = f"{cited.file} {cited.sheet}" if cited.sheet else cited.file
    return citation(definitions().tenders[tid].reference, document, cited.page)
