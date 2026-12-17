"""`/tender`, `/gaps` and `/checklist`: the card, what the tender asks, and questions with buttons
(§14.3, §15.10)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from django.db import transaction

from tenderscout import checklists
from tenderscout.checklists.answers import Question
from tenderscout.db.choices import REQUIREMENT_STAGES
from tenderscout.db.models import Requirement, Tender
from tenderscout.extract import is_verified
from tenderscout.facts.display import place
from tenderscout.notify.subject import about, one_line
from tenderscout.packs.requirements import (
    GAPS,
    NOTHING_READ,
    UNVERIFIED,
    newest_matches,
)
from tenderscout.packs.summary import words
from tenderscout.telegram.api import Button
from tenderscout.telegram.card import card, card_buttons
from tenderscout.telegram.messages import Message, say

QUESTIONS_PER_MESSAGE = 8
MAX_WORDS = 200
ICONS = {"MET": "✅", "PARTIAL": "🟡", "NOT_MET": "❌", "UNKNOWN": "❓"}


def tender(one: Tender, _: str) -> list[Message]:
    """The card with its buttons, the requirements, and the checklist with its open questions."""
    with transaction.atomic():  # `compare` stores the differences again
        checklist = checklists.compare(one.pk)
    return [
        Message(card(one), card_buttons(one)),
        Message(_requirements(one)),
        Message(checklist.as_text()),
        *ask(checklist.questions),
    ]


def gaps(one: Tender, _: str) -> list[Message]:
    """Every requirement that we do not meet, or do not know of, with what to do."""
    matches = newest_matches(one)
    if not matches:
        return say(f"{about(one)}\nThis tender has not been assessed yet.")
    lines = []
    for row in _rows(one):
        match = matches.get(row.pk)
        if match and match.status in GAPS:
            lines.append(f"{ICONS[match.status]} {words(row.stage)}: {_cited(row)}")
            lines += [f"   {one_line(match.explanation)}"] if match.explanation else []
    return say("\n".join([about(one), *(lines or ["No gaps."])]))


def checklist(arguments: str) -> list[Message]:
    page = checklists.checklist(f"/checklist {arguments}")
    return [
        Message("\n".join([page.title, *page.notes])),
        *ask(page.questions),
    ]


def ask(questions: Sequence[Question]) -> list[Message]:
    """The questions in groups, with a row of numbered buttons for each. A figure is typed."""
    messages = []
    for start in range(0, len(questions), QUESTIONS_PER_MESSAGE):
        group = list(
            enumerate(questions[start : start + QUESTIONS_PER_MESSAGE], start + 1)
        )
        lines = []
        for number, one in group:
            lines.append(f"{number}. {one.status.icon} {one_line(one.text)}")
            seen = f"{one.seen} · " if one.seen else ""
            lines.append(f"   {one.status.text} · {seen}{one.how}")
        rows = [
            [Button(f"{number}. {b.label}", b.data) for b in one.buttons]
            for number, one in group
            if one.buttons
        ]
        messages.append(Message("\n".join(lines), rows))
    return messages


def _requirements(one: Tender) -> str:
    """A line per stage, then every mandatory one: failing any of them disqualifies a bid."""
    rows = _rows(one)
    if not rows:
        return NOTHING_READ
    matches = newest_matches(one)
    status = {row.pk: matches[row.pk].status for row in rows if row.pk in matches}
    lines = ["Requirements"]
    for stage in REQUIREMENT_STAGES:
        ids = [row.pk for row in rows if row.stage == stage]
        counts = Counter(words(status.get(pk) or "NOT_ASSESSED").lower() for pk in ids)
        if ids:
            parts = ", ".join(f"{n} {name}" for name, n in counts.most_common())
            lines.append(f"{words(stage)}: {len(ids)} ({parts})")
    mandatory = [row for row in rows if row.stage == "MANDATORY"]
    if mandatory:
        lines += ["", "Mandatory, one by one"]
        lines += [
            f"{ICONS.get(status.get(r.pk) or '', '·')} {_cited(r)}" for r in mandatory
        ]
    return "\n".join([*lines, "", f"What is open: /gaps {one.pk}"])


def _rows(one: Tender) -> list[Requirement]:
    rows = Requirement.objects.filter(tender=one).order_by("pk")
    return list(rows.prefetch_related("sourcecitation_set__document"))


def _cited(row: Requirement) -> str:
    """The requirement and where it stands. The e-mail has its exact words."""
    text = one_line(row.text)
    if len(text) > MAX_WORDS:
        text = f"{text[: MAX_WORDS - 1]}…"
    citation = next(iter(row.sourcecitation_set.all()), None)
    if citation is None:
        return f"{text} {UNVERIFIED}"
    where = ", ".join([f"«{citation.document.title}»", *place(citation)])
    doubt = "" if is_verified(row) else f" {UNVERIFIED}"
    return f"{text} [{one_line(where)}]{doubt}"
