"""The catalogue as people read it: the columns of §15.5, where the counts come from, who checked."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from common.app_config_models import METHOD_CODES
from tenderscout.catalogue.status import Statuses
from tenderscout.db.choices import REQUIREMENT_STAGES
from tenderscout.db.models import CatalogueItem, CatalogueVersion

PERCENT_FROM = 50  # tenders (§15.5: below that, counts only)
SHOWN_VALUES = 3  # of one threshold


def frequency_text(count: int, of: int) -> str:
    """`7 of 30`, or `37% (41 of 112)` from 50 tenders on."""
    text = f"{count} of {of}"
    if of < PERCENT_FROM:
        return text
    percent = f"{count / of:.0%}"
    return f"{'under 1%' if count and percent == '0%' else percent} ({text})"


@dataclass(frozen=True)
class Entry:
    key: str
    stage: str
    level: str
    item: str
    count: int
    of: int
    threshold: str
    issuing_body: str
    validity: str
    lead_time: str
    status: str  # HELD, EXPIRING, MISSING, UNKNOWN or PER_BID
    status_text: str
    priority: str
    by_method: str
    entity_types: str
    citations: list[str]

    @property
    def frequency(self) -> str:
        return frequency_text(self.count, self.of)


class Catalogue:
    """One version, with our status of today."""

    def __init__(self, version: CatalogueVersion) -> None:
        self._row = version
        self._items = list(version.catalogueitem_set.all())
        self._statuses = Statuses()

    @property
    def version(self) -> int:
        return self._row.version

    @property
    def label(self) -> str:
        sample, learned = self._row.sample_count, self._row.learned_count
        if not learned:
            return f"sample of {sample} tenders"
        total = f"{sample + learned} tenders: {learned} learned by the bot"
        return f"{total}, {sample} of the first sample" if sample else total

    @property
    def notes(self) -> list[str]:
        """What a reader must know. Show them with every list made from the catalogue."""
        row, notes = self._row, []
        if row.sample_count:
            who = (
                f"A person has checked {row.sample_checked} of the {row.sample_count}"
                if row.sample_checked
                else f"No person has checked the analyses of the {row.sample_count}"
            )
            notes += [
                f"{who} sample tenders.",
                "We chose the sample tenders: their counts show what happens, not how often it"
                " happens nationally.",
            ]
        if row.learned_count:
            checked = row.learned_checked or "none"
            notes.append(
                f"A person has checked {checked} of the {row.learned_count} learned tenders."
            )
        if row.unmatched_count:
            notes.append(
                f"{row.unmatched_count} requirements of the learned tenders matched no item and"
                " are not counted."
            )
        return notes

    def entries(
        self, *, method: str | None = None, level: str | None = None
    ) -> list[Entry]:
        """By stage, then the most frequent first. With a method: only the items its tenders ask
        for, counted over that method's tenders."""
        if method is not None and method not in METHOD_CODES:
            raise ValueError(f"no procurement method {method}")
        entries = [
            self._entry(item, *_counts(item, method))
            for item in self._items
            if level in (None, item.level)
        ]
        shown = [e for e in entries if e.count]
        return sorted(
            shown, key=lambda e: (REQUIREMENT_STAGES.index(e.stage), -e.count, e.item)
        )

    def as_text(self, *, method: str | None = None, level: str | None = None) -> str:
        """Plain text. Escape it before use in HTML: it holds words of tenders."""
        lines = [self.title, *self.notes]
        stage = None
        for entry in self.entries(method=method, level=level):
            if entry.stage != stage:
                stage = entry.stage
                lines += ["", stage]
            lines += [
                f"- {entry.item} [{entry.key}]",
                f"  {entry.frequency} · {entry.level} · priority {entry.priority}"
                f" · our status: {entry.status_text}",
            ]
            details = {
                "Usually": entry.threshold,
                "From": entry.issuing_body,
                "Lead time": entry.lead_time,
                "Seen in": "; ".join(entry.citations),
            }
            lines += [f"  {name}: {text}" for name, text in details.items() if text]
        return "\n".join(lines)

    @property
    def title(self) -> str:
        return f"Compliance Catalogue, version {self.version}: {self.label}"

    def _entry(self, item: CatalogueItem, count: int, of: int) -> Entry:
        status, status_text = self._statuses.of(item)
        methods = (f"{m} {frequency_text(*n)}" for m, n in item.by_method.items())
        kinds = (f"{kind} {n}" for kind, n in item.entity_types.items())
        return Entry(
            key=item.key,
            stage=item.stage,
            level=item.level,
            item=item.item,
            count=count,
            of=of,
            threshold=_threshold(item),
            issuing_body=item.issuing_body or "",
            validity=item.validity or "",
            lead_time=item.lead_time or "",
            status=status,
            status_text=status_text,
            priority=item.priority,
            by_method=", ".join(methods),
            entity_types=", ".join(kinds),
            citations=[_citation(c) for c in item.citations],
        )


def latest() -> Catalogue | None:
    """The newest version, or None before `load_sample`."""
    row = CatalogueVersion.objects.order_by("-version").first()
    return Catalogue(row) if row else None


def _counts(item: CatalogueItem, method: str | None) -> tuple[int, int]:
    if method is None:
        return item.frequency_count, item.sample_size
    count, of = item.by_method.get(method, (0, 0))
    return count, of


def _threshold(item: CatalogueItem) -> str:
    parts = [item.typical_threshold] if item.typical_threshold else []
    for name, seen in item.thresholds.items():
        ranked = sorted(seen["values"].items(), key=lambda pair: -pair[1])
        values = [f"{v} ({n} of {seen['stated']})" for v, n in ranked[:SHOWN_VALUES]]
        parts.append(f"learned {name.replace('_', ' ')}: {', '.join(values)}")
    return "; ".join(parts)


def _citation(cited: dict[str, Any]) -> str:
    page = f"p. {cited['page']}" if cited["page"] is not None else None
    return ", ".join(p for p in (cited["tender"], cited["document"], page) if p)
