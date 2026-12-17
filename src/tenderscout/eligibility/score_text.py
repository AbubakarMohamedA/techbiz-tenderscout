"""The Estimated Score in words, for the e-mail, the Telegram topic and the draft (§11.9.1, §11.9.4)."""

from __future__ import annotations

from collections.abc import Iterable
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING

from tenderscout.eligibility.gate import Mandatory
from tenderscout.eligibility.marking import Kind, Mark
from tenderscout.eligibility.score_table import ScoreBasis
from tenderscout.eligibility.verdict import ALL_LOTS

if TYPE_CHECKING:
    from tenderscout.eligibility.estimate import Estimate

LIMITS = (
    "This is an estimate. Evaluators decide, and what they judge is assumed. It rests on our own"
    " true/false answers, and covers the mandatory and technical stages only."
)
MOST_TO_RAISE = 3
_MAX_WORDS = 120
_GATES = {
    Mandatory.PASS: "PASS",
    Mandatory.FAIL: "FAIL",
    Mandatory.NOT_CONFIRMED: "NOT CONFIRMED",
}


def as_text(one: Estimate) -> str:
    lot = "" if one.lot == ALL_LOTS else f"Lot {one.lot}: "
    gate = f"Mandatory: {one.gate.met}/{one.gate.total} {_GATES[one.gate.status]}"
    lines = [f"{lot}{_headline(one)} · {gate}", *_gate(one)]
    if one.score is not None:
        lines += [_parts(one), *_listed(one)]
    lines += [one.price, *one.notes, LIMITS]
    return "\n".join(lines)


def how_to_raise(one: Estimate) -> list[str]:
    """The most points first: what to answer, and which gap to close."""
    open_marks = [m for m in one.marks if m.kind is not Kind.ASSUMED and m.missed > 0]
    lines = []
    for mark in _largest(open_marks)[:MOST_TO_RAISE]:
        start = "Answer what is open on" if mark.kind is Kind.WAITING else "Improve"
        points = _plain(mark.missed * 100 / one.table.total)
        lines.append(f"{start} {_words(mark)}: up to +{points}")
    return lines


def shown(score: Decimal, pass_mark: Decimal | None = None) -> str:
    """Whole points out of 100. A score just under the pass mark is not rounded up to it."""
    whole = score.quantize(Decimal(1), ROUND_HALF_UP)
    if pass_mark is not None and score < pass_mark <= whole:
        whole = score.quantize(Decimal(1), ROUND_DOWN)
    return f"{whole}/100"


def _headline(one: Estimate) -> str:
    if one.score is None:
        return "Estimated score: none"
    score = shown(one.score, one.pass_mark)
    if one.basis is ScoreBasis.YES_NO_SHARE:
        met = sum(m.marks > 0 for m in one.marks)
        return f"Estimated score: {met} of {len(one.marks)} requirements met = {score}"
    if one.greyed:
        score = f"would be {score} once fixed"
    return f"Estimated score: {score} · {_pass_mark(one, one.score)}"


def _pass_mark(one: Estimate, score: Decimal) -> str:
    if one.passes is None:
        return "pass mark not stated"
    name = f"pass mark {_plain(one.pass_mark)}" if one.pass_mark else "pass marks"
    if not one.passes:
        waits = " before the open answers" if one.waiting else ""
        return f"{name}: would not pass{waits}"
    if one.pass_mark is None:
        return f"{name}: passes"
    return f"{name}: passes by {_plain(score - one.pass_mark)}"


def _gate(one: Estimate) -> list[str]:
    gate = one.gate
    if gate.status is Mandatory.PASS:
        return []
    if gate.status is Mandatory.NOT_CONFIRMED:
        start = "To confirm before closing:"
    elif gate.fixable:
        start = "Would be disqualified unless fixed before closing:"
    else:
        start = "Would be disqualified unless fixed, and not all of it can be in time:"
    return [start, *(f"- {reason}" for reason in gate.reasons)]


def _parts(one: Estimate) -> str:
    assumed = f"Assumed: {_plain(one.assumed)}"
    if one.assumed and one.basis is ScoreBasis.TENDER_TABLE:
        assumed += f" ({one.share.pct}% of the points)"
    return (
        f"Certain: {_plain(one.certain)} · {assumed}"
        f" · Waiting for answers: {_plain(one.waiting)}"
    )


def _listed(one: Estimate) -> list[str]:
    missed = [m for m in one.marks if m.kind is Kind.CERTAIN and m.missed > 0]
    waiting = [m for m in one.marks if m.kind is Kind.WAITING]
    assumed = [m for m in one.marks if m.kind is Kind.ASSUMED]
    lines = []
    if one.shortfalls:
        lines += ["Below a minimum:", *(f"- {text}" for text in one.shortfalls)]
    for title, marks in (("Points we miss:", missed), ("Waiting:", waiting)):
        lines += [title, *(_line(m, one) for m in _largest(marks))] if marks else []
    if assumed:
        lines.append(f"Assumed: {'; '.join(_words(m) for m in assumed)}")
    return lines


def _line(mark: Mark, one: Estimate) -> str:
    points = _plain(mark.missed * 100 / one.table.total)
    return f"- {_words(mark)} (−{points}, {mark.item.source.as_text()}): {mark.why}"


def _largest(marks: Iterable[Mark]) -> list[Mark]:
    return sorted(marks, key=lambda mark: -mark.missed)


def _words(mark: Mark) -> str:
    text = " ".join(mark.item.text.split())
    return text if len(text) <= _MAX_WORDS else text[: _MAX_WORDS - 1] + "…"


def _plain(number: Decimal | None) -> str:
    return f"{round(number or Decimal(0), 2).normalize():f}"
