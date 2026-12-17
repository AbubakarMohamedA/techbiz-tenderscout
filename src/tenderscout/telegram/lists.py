"""`/today`, `/open` and `/top`: lists of tenders (§14.3)."""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable

from django.utils import timezone

from tenderscout.db.models import EligibilityAssessment, Tender
from tenderscout.eligibility import notice_for
from tenderscout.eligibility.gate import Mandatory
from tenderscout.eligibility.ranking import Chance, best_chances
from tenderscout.eligibility.score_text import shown
from tenderscout.eligibility.verdict import ALL_LOTS
from tenderscout.facts import deadlines
from tenderscout.notify.subject import about, one_line, short
from tenderscout.telegram.card import NOT_ASSESSED, decision_text
from tenderscout.telegram.messages import Message, decision_buttons, say

TOP_PER_MESSAGE, TOP = 5, 20


def today(_: str) -> list[Message]:
    """Software tenders first seen since midnight, with their verdicts."""
    midnight = dt.datetime.combine(
        timezone.localdate(), dt.time(), timezone.get_current_timezone()
    )
    found = Tender.objects.filter(is_software=True, first_seen_at__gte=midnight)
    lines = _lines(found)
    if not lines:
        return say("No software tender was found today.")
    return say("\n\n".join([f"Found today: {len(lines)}", *lines]))


def open_tenders(_: str) -> list[Message]:
    """All open software tenders, sorted by closing date."""
    lines = _lines(Tender.objects.filter(is_software=True, status="OPEN"), past=False)
    if not lines:
        return say("No software tender is open.")
    count = f"{len(lines)} open software tender{'' if len(lines) == 1 else 's'}"
    return say("\n\n".join([f"{count}, the first to close on top", *lines]))


def top(_: str) -> list[Message]:
    """Open tenders by estimated score, with buttons to decide."""
    chances = best_chances()
    if not chances:
        return say("No open tender has an estimated score that can win yet.")
    best = chances[:TOP]
    messages = []
    for start in range(0, len(best), TOP_PER_MESSAGE):
        group = list(enumerate(best[start : start + TOP_PER_MESSAGE], start + 1))
        text = "\n\n".join(_chance(number, one) for number, one in group)
        rows = [decision_buttons(one.tender_id, number) for number, one in group]
        messages.append(Message(text, rows))
    if rest := len(chances) - TOP:
        if rest > 0:
            messages += say(
                f"{rest} more have a lower score. /open lists every tender."
            )
    return messages


def _lines(tenders: Iterable[Tender], *, past: bool = True) -> list[str]:
    """Three lines per tender, earliest closing first. `past`: also those that have closed."""
    by_id = {tender.pk: tender for tender in tenders}
    verdicts = dict(
        EligibilityAssessment.objects.filter(tender_id__in=by_id)
        .order_by("id")
        .values_list("tender_id", "verdict")
    )
    now = timezone.now()
    return [
        "\n".join(
            [
                f"{line.text} · {_label(verdicts.get(line.tender_id))}",
                about(by_id[line.tender_id]),
                f"{decision_text(line.tender_id)} · /tender {line.tender_id}",
            ]
        )
        for line in deadlines(by_id)
        if past or line.at is None or line.at > now
    ]


def _label(verdict: str | None) -> str:
    return notice_for(verdict).label if verdict else NOT_ASSESSED


def _chance(number: int, one: Chance) -> str:
    star = "⭐ " if one.star else ""
    lot = "" if one.lot == ALL_LOTS else f" (lot {one_line(one.lot)})"
    gate = "" if one.mandatory == Mandatory.PASS else " · gaps to close first"
    below = " · below its pass mark" if one.passes is False else ""
    return "\n".join(
        [
            f"{number}. {star}{shown(one.score)}{lot}{gate}{below}",
            short(one.title),
            f"Closes: {one.closes}",
            f"{decision_text(one.tender_id)} · /tender {one.tender_id}",
        ]
    )
