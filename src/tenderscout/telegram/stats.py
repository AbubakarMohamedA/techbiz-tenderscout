"""`/stats <keyword or PE>`: what was awarded before, to whom and for how much (§14.3, §15). The
awards come with the portals' contract lists (FR-010, FR-012)."""

from __future__ import annotations

from statistics import median

from django.db.models import F, Q

from tenderscout.db.models import Award
from tenderscout.notify.subject import one_line, short
from tenderscout.telegram.messages import Message, say

USAGE = "/stats <keyword or entity>, for example /stats payroll"
SHOWN = 10


def stats(words: str) -> list[Message]:
    if not words:
        return say(USAGE)
    rows = Award.objects.filter(
        Q(tender__title__icontains=words)
        | Q(tender__pe__name__icontains=words)
        | Q(supplier_name__icontains=words)
    ).select_related("tender__pe")
    awards = list(rows.order_by(F("award_date").desc(nulls_last=True), "-id"))
    if not awards:
        return say(f"No award on record matches “{one_line(words)[:100]}”.")
    lines = [f"{len(awards)} award{'' if len(awards) == 1 else 's'}"]
    prices = [award.amount for award in awards if award.amount]
    if prices:
        lines.append(
            f"Lowest {_kes(min(prices))}, middle {_kes(median(prices))},"
            f" highest {_kes(max(prices))}"
        )
    return say("\n\n".join(["\n".join(lines), *map(_award, awards[:SHOWN])]))


def _award(award: Award) -> str:
    tender = award.tender
    entity = tender.pe.name if tender and tender.pe else None
    day = f"{award.award_date:%d/%m/%Y}" if award.award_date else "no date"
    price = _kes(award.amount) if award.amount else "no price"
    supplier = one_line(award.supplier_name or "") or "supplier not given"
    return "\n".join(
        [
            short(tender.title) if tender else "Tender not recorded",
            *([one_line(entity)] if entity else []),
            f"{supplier} · {price} · {day}",
        ]
    )


def _kes(amount: object) -> str:
    return f"KES {amount:,.0f}"
