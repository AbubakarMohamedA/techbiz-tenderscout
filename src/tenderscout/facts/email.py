"""Conflicts and open questions of a tender, as the per-tender e-mail (FR-032) shows them."""

from __future__ import annotations

from dataclasses import dataclass

from tenderscout.db.models import OpenQuestion
from tenderscout.facts.choice import Fact, is_verified, load
from tenderscout.facts.display import label, lot_prefix, place, value_text
from tenderscout.facts.observation import is_date
from tenderscout.facts.questions import OPEN, conflicts
from tenderscout.facts.sources import NAMES, SourceKind


@dataclass(frozen=True)
class Shown:
    """One of the values in conflict, with where it was read."""

    text: str
    source: str
    chosen: bool
    verified: bool  # its words were found on that page
    document: str | None = None
    page: int | None = None
    sheet: str | None = None
    snippet: str | None = None
    where: str = ""

    def as_text(self) -> str:
        parts = [self.source]
        parts += [f"«{self.document}»"] if self.document else []
        parts += [self.where] if self.where else []
        line = f"{self.text}: {', '.join(parts)}"
        if self.snippet:
            line += f': "{self.snippet}"'
        line += "" if self.verified else " [words not found on that page: check]"
        return line + (" [chosen]" if self.chosen else "")


@dataclass(frozen=True)
class Conflict:
    label: str
    values: list[Shown]
    is_date: bool


@dataclass(frozen=True)
class Section:
    conflicts: list[Conflict]
    questions: list[str]

    def as_text(self) -> str:
        """Plain text; empty when there is nothing to say. Escape it before use in HTML: it
        quotes the tender's own words."""
        lines: list[str] = []
        if self.conflicts:
            lines.append("The documents disagree")
        for conflict in self.conflicts:
            lines.append(f"- {conflict.label}")
            lines += [f"  * {value.as_text()}" for value in conflict.values]
            if conflict.is_date:
                lines.append("  Alerts use the earliest until a person confirms one.")
        if self.questions:
            lines += [
                "Questions for the procuring entity",
                "A person decides whether to ask them. The bot does not send them.",
                *(f"{i}. {text}" for i, text in enumerate(self.questions, start=1)),
            ]
        return "\n".join(lines)


def email_section(tender_id: int) -> Section:
    groups = load([tender_id]).get(tender_id, {})
    rows = OpenQuestion.objects.filter(tender_id=tender_id, status=OPEN)
    return Section(
        conflicts=[
            Conflict(
                lot_prefix(lot) + label(key), [_shown(f) for f in facts], is_date(key)
            )
            for key, lot, facts in conflicts(groups)
        ],
        questions=list(rows.order_by("id").values_list("question", flat=True)),
    )


def _shown(fact: Fact) -> Shown:
    text, source = value_text(fact), NAMES[SourceKind(fact.source_kind)]
    citation = next(iter(fact.sourcecitation_set.all()), None)
    if citation is None:
        return Shown(text, source, fact.is_chosen, verified=True)
    return Shown(
        text,
        source,
        fact.is_chosen,
        verified=is_verified(fact),
        document=citation.document.title,
        page=citation.page,
        sheet=citation.sheet,
        snippet=citation.snippet,
        where="".join(place(citation)),
    )
