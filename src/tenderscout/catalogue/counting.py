"""Count which tenders ask for which item, over the sample and the learned tenders (§15.5 step 5)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from tenderscout.catalogue.definitions import Item, definitions

HIGH_FROM = 0.30  # of the tenders (§15.5, column Priority)
EXAMPLES = 3  # source references per item


@dataclass
class Asked:
    """What one tender says about one item."""

    stage: str | None = None
    knockout: bool = False
    citation: dict[str, Any] | None = None
    thresholds: dict[str, set[str]] = field(default_factory=dict)


@dataclass
class CountedTender:
    method: str | None
    entity_type: str | None
    checked: bool
    asks: dict[str, Asked]
    learned: bool = False
    learned_at: datetime | None = None
    unmatched: int = 0


def sample_tenders(
    learned_refs: set[str], learned_egp: set[str]
) -> list[CountedTender]:
    """The analysed tenders, without those the bot has learned itself since. References are
    compared as `normalise_ref` writes them."""
    from tenderscout.portals.by_hand import normalise_ref

    defs = definitions()
    return [
        CountedTender(
            method=tender.method,
            entity_type=tender.entity_type,
            checked=tender.checked,
            asks={i.key: _sample_asked(i, tid) for i in defs.items if tid in i.tenders},
        )
        for tid, tender in defs.tenders.items()
        if normalise_ref(tender.reference) not in learned_refs
        and tender.egp_id not in learned_egp
    ]


def _sample_asked(item: Item, tid: str) -> Asked:
    cited = next((c for c in item.citations if c.tender == tid), None)
    if cited is None:
        return Asked()
    reference = definitions().tenders[tid].reference
    document = f"{cited.file} {cited.sheet}" if cited.sheet else cited.file
    return Asked(citation=citation(reference, document, cited.page))


def citation(
    tender: str,
    document: str | None,
    page: int | None,
    requirement_id: int | None = None,
) -> dict[str, Any]:
    return {
        "tender": tender,
        "document": document,
        "page": page,
        "requirement_id": requirement_id,
    }


def rows(tenders: Sequence[CountedTender]) -> list[dict[str, Any]]:
    """The columns of every `catalogue_item` row. Give the learned tenders first, newest first:
    the examples are taken in that order."""
    learned = [t for t in tenders if t.learned]
    known = definitions().items
    keys = {key for t in learned for key in t.asks} - {item.key for item in known}
    new = [_new_item(key, learned) for key in sorted(keys)]
    # The sample was never searched for a new type, so it counts over the learned tenders only.
    return [_row(i, tenders) for i in known] + [_row(i, learned) for i in new]


def _new_item(key: str, learned: Iterable[CountedTender]) -> Item:
    asked = [t.asks[key] for t in learned if key in t.asks]
    stages = Counter(a.stage for a in asked if a.stage)
    return Item(
        key=key,
        item=key.replace("_", " ").capitalize(),
        stage=stages.most_common(1)[0][0],
        answer_key=key,
        knockout=any(a.knockout for a in asked),
    )


def _row(item: Item, tenders: Sequence[CountedTender]) -> dict[str, Any]:
    asking = [t for t in tenders if item.key in t.asks]
    of = Counter(t.method for t in tenders if t.method)
    count = Counter(t.method for t in asking if t.method)
    share = len(asking) / len(tenders) if tenders else 0
    cited = [c for t in asking if (c := t.asks[item.key].citation)]
    facts = item.model_dump(exclude={"answer_key", "tenders", "citations"})
    return facts | {
        "compliance_key_id": item.answer_key,
        "frequency_count": len(asking),
        "sample_size": len(tenders),
        "by_method": {method: [count[method], of[method]] for method in sorted(of)},
        "entity_types": dict(Counter(t.entity_type for t in asking if t.entity_type)),
        "thresholds": threshold_counts([t.asks[item.key] for t in asking]),
        "priority": "HIGH" if item.knockout or share >= HIGH_FROM else "NORMAL",
        "citations": cited[:EXAMPLES],
    }


def threshold_counts(asked: Iterable[Asked]) -> dict[str, Any]:
    """Per threshold: how many tenders state one, and how many state each value."""
    found: dict[str, list[set[str]]] = {}
    for one in asked:
        for name, values in one.thresholds.items():
            found.setdefault(name, []).append(values)
    return {
        name: {
            "stated": len(tenders),
            "values": dict(Counter(v for values in tenders for v in sorted(values))),
        }
        for name, tenders in found.items()
    }
