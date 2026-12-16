"""A method checklist as people read it: tier, item, question, how often, where the counts come
from and who checked them (§15.10.1)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from django.conf import settings

from tenderscout.catalogue.show import frequency_text
from tenderscout.checklists.counting import CORE, IF_ENOUGH, OWN
from tenderscout.checklists.definitions import definitions
from tenderscout.db.choices import REQUIREMENT_STAGES
from tenderscout.db.models import MethodChecklistItem, MethodChecklistVersion

TIERS = (CORE, "COMMON")


@dataclass(frozen=True)
class Entry:
    key: str
    tier: str
    stage: str
    level: str
    item: str
    question: str
    count: int
    of: int
    threshold: str
    examples: list[str]
    recorded: dict[str, Any]  # `usual_threshold`, for `usual.usual`

    @property
    def frequency(self) -> str:
        return frequency_text(self.count, self.of)


class Checklist:
    """One version of one method's checklist."""

    def __init__(self, version: MethodChecklistVersion) -> None:
        self._row = version
        self._items = list(
            MethodChecklistItem.objects.filter(
                method=version.method, version=version.version
            )
        )

    @property
    def method(self) -> str:
        return str(self._row.method)

    @property
    def version(self) -> int:
        return int(self._row.version)

    @property
    def tenders(self) -> int:
        return int(self._row.sample_count + self._row.learned_count)

    @property
    def provisional(self) -> bool:
        """Fewer tenders than §15.10.1 asks for before a checklist means much."""
        limits = settings.TENDERSCOUT_CONFIG.settings.checklists
        return self.tenders < limits.min_examples_for_own_checklist

    @property
    def label(self) -> str:
        sample, learned = self._row.sample_count, self._row.learned_count
        total = tenders_text(self.tenders)
        if not learned:
            return f"{total} (sample of {len(definitions().tenders)} tenders)"
        first = f", {sample} of the first sample" if sample else ""
        return f"{total} ({learned} learned by the bot{first})"

    @property
    def title(self) -> str:
        return f"{self.method} checklist, version {self.version}: {self.label}"

    @property
    def notes(self) -> list[str]:
        """What a reader must know. Show them with every list made from the checklist."""
        row, notes = self._row, []
        if row.sample_count:
            notes += [
                (
                    f"A person has checked {row.sample_checked} of these {row.sample_count}"
                    " sample tenders."
                    if row.sample_checked
                    else "No person has checked the analyses of these"
                    f" {row.sample_count} sample tenders."
                ),
                "We chose the sample tenders: their counts show what these tenders asked for,"
                " not how often Kenyan tenders ask for it.",
            ]
        if row.learned_count:
            notes.append(
                f"A person has checked {row.learned_checked} of the {row.learned_count}"
                " learned tenders."
                if row.learned_checked
                else f"No person has checked the {row.learned_count} learned tenders."
            )
        if self.provisional:
            least = settings.TENDERSCOUT_CONFIG.settings.checklists
            notes.append(
                f"Only {tenders_text(self.tenders)}: below"
                f" {least.min_examples_for_own_checklist}, Core and Common say little and one"
                " more tender can move an item. Read it as examples."
            )
        return notes

    def entries(self) -> list[Entry]:
        """Core, then Common; by stage, then the most frequent first."""
        entries = [self._entry(item) for item in self._items]
        return sorted(
            entries,
            key=lambda e: (
                TIERS.index(e.tier),
                REQUIREMENT_STAGES.index(e.stage),
                -e.count,
                e.item,
            ),
        )

    def _entry(self, item: MethodChecklistItem) -> Entry:
        key = item.item_key_id
        return Entry(
            key=key,
            tier=item.tier,
            stage=item.stage,
            level=item.level,
            item=item.standard_wording or key,
            question=(self._row.questions or {}).get(key, ""),
            count=item.frequency_count,
            of=item.sample_size,
            threshold=_threshold(item.usual_threshold or {}),
            examples=[_example(c) for c in (self._row.examples or {}).get(key, [])],
            recorded=item.usual_threshold or {},
        )

    def as_text(self) -> str:
        """Plain text. Escape it before use in HTML: it holds words of tenders."""
        lines = [self.title, *self.notes]
        tier = None
        for entry in self.entries():
            if entry.tier != tier:
                tier = entry.tier
                lines += ["", tier.title()]
            details = {
                "Question": entry.question,
                "Seen": f"{entry.frequency} · {entry.stage} · {entry.level}",
                "Usually": entry.threshold,
                "Seen in": "; ".join(entry.examples),
            }
            lines.append(f"- {entry.item} [{entry.key}]")
            lines += [f"  {name}: {text}" for name, text in details.items() if text]
        return "\n".join(lines)


def latest(method: str) -> Checklist | None:
    """The newest version of a method's checklist, or None when it has none."""
    row = (
        MethodChecklistVersion.objects.filter(method=method)
        .order_by("-version")
        .first()
    )
    return Checklist(row) if row else None


def standard(method: str | None) -> tuple[Checklist | None, str | None]:
    """The checklist that tenders of a method are compared with, and a note when it is not the
    method's own: TWO_STAGE and RESTRICTED use the OPEN one until they have enough examples."""
    own = latest(method) if method else None
    if own or method not in IF_ENOUGH:
        return own, None
    note = (
        f"Too few {method} tenders for a checklist of their own: this is the OPEN one."
    )
    return latest("OPEN"), note


def every_latest() -> list[Checklist]:
    """The newest checklist of every method that has one, in the order of §15.10.1."""
    found = (latest(method) for method in (*OWN, *IF_ENOUGH))
    return [checklist for checklist in found if checklist]


def _threshold(threshold: dict[str, Any]) -> str:
    parts = [threshold["text"]] if threshold.get("text") else []
    for name, seen in threshold.get("learned", {}).items():
        ranked = sorted(seen["values"].items(), key=lambda pair: -pair[1])
        values = [f"{v} ({n} of {seen['stated']})" for v, n in ranked[:3]]
        parts.append(f"learned {name.replace('_', ' ')}: {', '.join(values)}")
    return "; ".join(parts)


def _example(cited: dict[str, Any]) -> str:
    page = f"p. {cited['page']}" if cited.get("page") is not None else None
    return ", ".join(p for p in (cited["tender"], cited.get("document"), page) if p)


def tenders_text(count: int) -> str:
    return f"{count} tender{'' if count == 1 else 's'}"
