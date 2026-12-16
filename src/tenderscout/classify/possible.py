""" "Possible software tenders, please check" (§9.1): what Claude is unsure about. The Deadline Board
(FR-044) shows the rows; `possible_section()` is the same as plain text."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from django.db.models import F, Q, QuerySet
from django.utils import timezone

from tenderscout.classify.decisions import ENTITY, OPEN
from tenderscout.classify.prompt import KIND
from tenderscout.db.models import AuditLog, Tender, TenderSource
from tenderscout.llm.queue import unfinished

HEADING = "Possible software tenders, please check"
# Where a tender has no address of its own: the portal's list, to look up the reference.
LIST_PAGES = {
    "PPIP": "https://tenders.go.ke/tenders",
    "EGP": "https://egpkenya.go.ke/tender",
}


@dataclass(frozen=True)
class PossibleTender:
    tender_id: int
    title: str
    reference: str | None
    entity: str | None
    closing_at: datetime | None
    confidence: float
    reason: str
    links: tuple[str, ...]  # one per portal


def possible_tenders() -> list[PossibleTender]:
    """The open ones, soonest closing first."""
    found = _open_tenders().filter(is_software=None, software_confidence__isnull=False)
    ordered = found.select_related("pe").order_by(
        F("closing_at").asc(nulls_last=True), "id"
    )
    return [_row(tender) for tender in ordered]


def possible_section() -> str:
    rows = possible_tenders()
    lines = [HEADING, *(_lines(row) for row in rows)]
    if not rows:
        lines.append("None tonight.")
    waiting = _open_tenders().filter(
        pk__in=unfinished().filter(kind=KIND).values("tender_id")
    )
    if count := waiting.count():
        lines.append(f"{count} more not classified yet: Claude has not answered.")
    return "\n\n".join(lines)


def _open_tenders() -> QuerySet[Tender]:
    in_time = Q(closing_at=None) | Q(closing_at__gt=timezone.now())
    return Tender.objects.filter(in_time, status=OPEN)


def _row(tender: Tender) -> PossibleTender:
    rows = AuditLog.objects.filter(entity=ENTITY, entity_id=str(tender.pk))
    decision: Any = rows.order_by("-id").values_list("details", flat=True).first()
    sources = TenderSource.objects.filter(tender=tender).order_by("id")
    return PossibleTender(
        tender_id=tender.pk,
        title=tender.title,
        reference=tender.tender_ref,
        entity=tender.pe.name if tender.pe else None,
        closing_at=tender.closing_at,
        confidence=float(tender.software_confidence or 0),
        reason=(decision or {}).get("reason", ""),
        links=tuple(s.portal_url or LIST_PAGES[s.portal] for s in sources),
    )


def _lines(row: PossibleTender) -> str:
    closes = "no closing date"
    if row.closing_at:
        closes = f"closes {timezone.localtime(row.closing_at):%a %d %b %Y %H:%M}"
    about = [row.reference or "no reference", row.entity or "entity not given", closes]
    return "\n".join(
        [
            row.title,
            " · ".join(about),
            f"{row.confidence:.0%} likely: {row.reason}",
            *row.links,
            f"/promote {row.tender_id}",
        ]
    )
