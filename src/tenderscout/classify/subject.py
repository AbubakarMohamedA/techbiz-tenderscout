"""What a recorded tender says it is about, from the records of both portals: the title and, where
there is one, the description (PPIP's list, e-GP's notice)."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from tenderscout.db.models import Tender, TenderSource
from tenderscout.llm.kinds import Chunk

MAX_NOTICE = 6_000  # characters: about the first two pages (§9.1 step 2)


@dataclass(frozen=True)
class Subject:
    parts: tuple[str, ...]  # titles and descriptions, each once
    lacks_notice: bool  # on e-GP, whose notice was not read yet

    @property
    def text(self) -> str:
        return " | ".join(self.parts)

    @property
    def text_id(self) -> str:
        """Changes when the text changes: then the tender is judged again."""
        return hashlib.sha256(self.text.encode()).hexdigest()[:16]


def subject_of(tender: Tender) -> Subject:
    parts: list[str] = []
    lacks_notice = False
    for source in TenderSource.objects.filter(tender=tender).order_by("id"):
        raw: dict[str, Any] = source.raw_json or {}
        if source.portal == "EGP" and "list" in raw:
            notice = raw.get("notice")
            lacks_notice = lacks_notice or notice is None
            parts += _texts(raw["list"], "tendertitle")
            # The second names are those of the page itself, the adapter's backup.
            parts += _texts(notice or {}, "tenderTitle", "Tender Title", "reqBrief")
        else:
            parts += _texts(raw, "title", "description")
    return Subject(_distinct(parts) or (tender.title,), lacks_notice)


def load_tenders(ids: Iterable[int]) -> dict[int, Chunk]:
    """The text that Claude reads, by tender id (§9.1 step 2)."""
    tenders = Tender.objects.select_related("pe").filter(pk__in=list(ids))
    return {t.pk: Chunk(t.pk, _card(t), f"tender {t.pk}") for t in tenders}


def _card(tender: Tender) -> str:
    title, *more = subject_of(tender).parts
    lines = [
        f"Title: {title}",
        f"Procuring entity: {tender.pe.name if tender.pe else 'not given'}",
        f"Procurement category: {tender.category or 'not given'}",
    ]
    if tender.is_registration_call:
        lines.append("Supplier registration call: yes")
    if more:
        lines.append(f"Notice: {'\n'.join(more)[:MAX_NOTICE]}")
    return "\n".join(lines)


def _texts(record: dict[str, Any], *names: str) -> list[str]:
    return [str(record[name]) for name in names if record.get(name)]


def _distinct(parts: Iterable[str]) -> tuple[str, ...]:
    found: dict[str, str] = {}
    for part in (" ".join(p.split()) for p in parts):
        found.setdefault(part.casefold(), part)
    return tuple(filter(None, found.values()))
