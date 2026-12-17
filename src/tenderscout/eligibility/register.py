"""One item of the Compliance Register against what a tender asks (§11.1, §12.3).

Our figures (turnover, years) are never written into the text: it is stored and sent.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date
from functools import cache
from typing import Any

from tenderscout.catalogue.definitions import definitions
from tenderscout.checklists.answers import NEEDED, item_name, question_text
from tenderscout.checklists.usual import Values, number, stated
from tenderscout.compliance.items import FRESH_MONTHS, Answer, item_of, runs_out
from tenderscout.db.models import ComplianceItem
from tenderscout.eligibility.lead_time import days_needed
from tenderscout.eligibility.outcome import Days, Outcome, Status
from tenderscout.extract.numbers import UNCONFIRMED
from tenderscout.triage.reserved import ANY, groups

AGPO = "AGPO_CERT"
_FOR_THE_VALIDITY = re.compile(
    r"\bvalid\b.{0,40}\b(tender|bid|proposal)('s)? validity", re.IGNORECASE
)
_DIGITS = re.compile(r"\d+")


@dataclass(frozen=True)
class Asks:
    """What one requirement says about an item."""

    text: str
    values: Values
    unconfirmed: frozenset[str]  # figures that the quoted words do not state
    not_before: date | None

    @classmethod
    def of(cls, text: str, normalised: Mapping[str, Any] | None) -> Asks:
        read = dict(normalised or {})
        return cls(
            text,
            stated(read),
            frozenset(read.get(UNCONFIRMED) or ()),
            _day(read.get("not_before")),
        )

    def largest(self, *names: str) -> float | None:
        """Of several values, the largest: it asks the most of us."""
        found = [v for name in names for v in self.values.get(name, set())]
        return max((v for v in found if isinstance(v, float)), default=None)


def hold_against(
    row: ComplianceItem, asks: Asks, days: Days, lead_time: str | None
) -> Outcome:
    name = _names().get(row.key) or item_name(row.key)
    if row.held is None and row.number_value is None:
        text = f"Not answered yet: {question_text(row.key)} (/comply {row.key})"
        return Outcome(Status.UNKNOWN, text, row.key, unanswered=True)
    if row.held is None or item_of(row.key).answer is Answer.FIGURE:
        return _figure(row, name, asks)
    if not row.held:
        text = f"{name}: not held. {_to_get(lead_time)}"
        return _missing(row, text, lead_time)
    return _grade(row, _dates(row, name, asks, days, lead_time), asks)


def reserved(
    reserved_group: str, row: ComplianceItem, days: Days, lead_time: str | None
) -> Outcome:
    """The certificate that an AGPO-reserved tender needs: current, and of its group."""
    found = hold_against(row, Asks.of("", None), days, lead_time)
    if found.status not in (Status.MET, Status.PARTIAL):
        return found
    asked = {code for code in reserved_group.split(",") if code != ANY}
    ours = groups(row.text_value)
    names = ", ".join(sorted(asked)).replace("AGPO_", "")
    if not asked or asked <= ours:
        return found
    if not ours:
        text = f"AGPO certificate held, but its group is not recorded; asked: {names}."
        return Outcome(Status.UNKNOWN, text, row.key, unanswered=True)
    if asked & ours:
        text = f"The tender names several AGPO groups ({names}): confirm which one."
        return Outcome(Status.UNKNOWN, text, row.key, unanswered=True)
    text = f"Reserved for {names}; our AGPO certificate is for another group."
    return Outcome(Status.NOT_MET, text, row.key)


def _figure(row: ComplianceItem, name: str, asks: Asks) -> Outcome:
    if row.number_value is None:
        text = f"{name}: the figure is not in the register ({row.key})."
        return Outcome(Status.UNKNOWN, text, row.key, unanswered=True)
    names = NEEDED.get(row.key, ())
    needed = asks.largest(*names)
    if needed is None:
        text = f"{name}: no figure was read in the tender. Compare it by hand."
        return Outcome(Status.UNKNOWN, text, row.key)
    asked = f"{name}: {number(needed)} asked"
    if row.number_value >= needed:
        return Outcome(Status.MET, f"{asked}; ours is enough.", row.key)
    if asks.unconfirmed & set(names):
        text = f"{asked}, more than ours, but the quote does not state it: check."
        return Outcome(Status.UNKNOWN, text, row.key)
    text = f"{asked}; ours is lower. This cannot be closed before the deadline."
    return Outcome(Status.NOT_MET, text, row.key, hard=True)


def _dates(
    row: ComplianceItem, name: str, asks: Asks, days: Days, lead_time: str | None
) -> Outcome:
    item = item_of(row.key)
    issued_on: date | None = row.issued_on
    if item.dated_by_issue and issued_on and asks.not_before:
        if issued_on < asks.not_before:
            since = f"{asks.not_before:%d/%m/%Y}"
            text = f"{name}: ours was issued before {since}. Request a new one."
            return _missing(row, text, lead_time)
    months = {int(v) for v in asks.values.get("within_months", set()) if _is_number(v)}
    last_day = runs_out(row, min(months, default=FRESH_MONTHS))
    if last_day is None:
        kind = "issue" if item.dated_by_issue else "expiry"
        note = f", {kind} date not recorded: check before submitting"
        text = f"{name}: held{note if item.needs_date else ''}."
        return Outcome(Status.MET, text, row.key)
    if last_day < days.today:
        text = f"{name}: ran out {last_day:%d/%m/%Y}. {_to_get(lead_time)}"
        return _missing(row, text, lead_time)
    needed, note = days.closing, ""
    if _FOR_THE_VALIDITY.search(asks.text):
        needed = days.validity_end or days.closing
        if days.validity_end is None:
            note = " It must last for the tender validity, but the validity period is not known."
            if last_day >= needed:
                text = f"{name}: valid to {last_day:%d/%m/%Y}.{note}"
                return Outcome(Status.PARTIAL, text, row.key)
    if last_day < needed:
        text = f"{name}: valid to {last_day:%d/%m/%Y}. Renew before {needed:%d/%m/%Y}."
        return Outcome(Status.PARTIAL, text + note, row.key)
    return Outcome(Status.MET, f"{name}: valid to {last_day:%d/%m/%Y}.", row.key)


def _grade(row: ComplianceItem, found: Outcome, asks: Asks) -> Outcome:
    """ICTA grades: 1 is the highest. What cannot be compared is left to a person."""
    wanted = asks.values.get("grade")
    if found.status is not Status.MET or not wanted:
        return found
    asked = [int(d) for value in wanted for d in _DIGITS.findall(_plain(value))]
    ours = [int(d) for d in _DIGITS.findall(row.text_value or "")]
    if asked and ours and min(ours) <= min(asked):
        return found
    grade = " or ".join(sorted(_plain(value).upper() for value in wanted))
    text = f"{found.text} The tender asks for grade {grade}: check ours."
    return replace(found, status=Status.PARTIAL, text=text)


def _missing(row: ComplianceItem, text: str, lead_time: str | None) -> Outcome:
    return Outcome(Status.NOT_MET, text, row.key, lead_days=days_needed(lead_time))


def _to_get(lead_time: str | None) -> str:
    known = lead_time and lead_time not in ("-", "Not stated")
    return f"Time to get it: {lead_time}." if known else "Time to get it: not known."


@cache
def _names() -> dict[str, str]:
    return {item.key: item.item for item in definitions().items}


def _plain(value: float | str) -> str:
    return value if isinstance(value, str) else f"{value:g}"


def _is_number(value: float | str) -> bool:
    return isinstance(value, float)


def _day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None
