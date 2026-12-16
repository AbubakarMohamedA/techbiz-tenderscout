"""Our true/false answers to the checklist items, and the buttons that set them (§15.10.2).

An answer is the item's row in the Compliance Register (§12.3), so it is given once and used by
every checklist and every tender. `checklist` is the `/checklist` command and `press` one of its
buttons; the Telegram bot (FR-043) shows the first and passes on the second.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from django.utils import timezone

from tenderscout.catalogue.definitions import definitions as catalogue
from tenderscout.checklists.definitions import definitions
from tenderscout.checklists.show import every_latest, standard
from tenderscout.checklists.usual import Values, number, usual
from tenderscout.compliance import NotClear
from tenderscout.compliance.items import FRESH_MONTHS, Answer, item_of, runs_out
from tenderscout.compliance.register import set_held
from tenderscout.db.models import ComplianceItem

HELD, NOT_HELD, UNKNOWN = "✅", "❌", "❓"

_COMMAND = re.compile(r"\s*/checklist(@\w+)?(\s+(?P<method>.*))?", re.DOTALL)
_BUTTON = re.compile(r"c(?P<held>[01]):(?P<key>.+)")  # at most 64 bytes for Telegram
# The threshold that a figure of the register is held against.
_NEEDED = {
    "AUDITED_ACCOUNTS_YEARS": ("count", "within_years"),
    "TURNOVER_AVG_3Y": ("min_value_kes",),
    "YEARS_IN_BUSINESS": ("min_years",),
}


@dataclass(frozen=True)
class Button:
    label: str
    data: str  # for `press`


@dataclass(frozen=True)
class Status:
    icon: str  # ✅ true, ❌ false or no longer valid, ❓ unknown
    text: str


@dataclass(frozen=True)
class Question:
    key: str
    text: str
    status: Status
    buttons: tuple[Button, ...]  # none for a figure: it is typed
    how: str  # the same answer as a typed command
    seen: str = ""  # "Core, 11 of 11"


@dataclass(frozen=True)
class Page:
    title: str
    notes: list[str] = field(default_factory=list)
    questions: list[Question] = field(default_factory=list)

    def as_text(self) -> str:
        """Plain text. Escape it before use in HTML."""
        lines = [self.title, *self.notes]
        for asked in self.questions:
            lines.append(f"{asked.status.icon} {asked.text}")
            lines.append(f"   {asked.status.text} · {asked.seen} · {asked.how}")
        return "\n".join(lines)


@dataclass(frozen=True)
class Unanswered:
    key: str
    question: str
    count: int  # tenders of the newest checklists that ask for it


def checklist(text: str) -> Page:
    """`/checklist <method>`: every item as a question, with our answer and its buttons."""
    command = _COMMAND.fullmatch(text)
    if command is None:
        raise ValueError("not a /checklist command")
    method = re.sub(r"[\s-]+", "_", (command["method"] or "").strip().upper())
    found, note = standard(method)
    if found is None:
        choices = [f"/checklist {one.method}" for one in every_latest()]
        return Page("Which checklist? There is one for:", choices)
    entries = found.entries()
    rows = ComplianceItem.objects.in_bulk([entry.key for entry in entries])
    today = timezone.localdate()
    questions = []
    for entry in entries:
        values = {n: {v} for n, v in usual(entry.key, entry.recorded).items()}
        status = status_of(entry.key, rows.get(entry.key), today, values)
        seen = f"{entry.tier.title()}, {entry.frequency}"
        questions.append(question(entry.key, status, seen))
    return Page(found.title, [*([note] if note else []), *found.notes], questions)


def press(data: str, *, actor: str) -> str:
    """Carry out a button and return the reply. `actor` is the role of the sender, never a name;
    the caller has already checked who may answer (FR-043)."""
    button = _BUTTON.fullmatch(data)
    if button is None or not ComplianceItem.objects.filter(pk=button["key"]).exists():
        return "Nothing was changed: this button is out of date. Send /checklist again."
    key, held = button["key"], button["held"] == "1"
    try:
        row, line = set_held(key, held, actor=actor)
    except NotClear as error:
        return f"Nothing was changed. {error} Send {_how(key)}"
    if held and item_of(key).needs_date and runs_out(row) is None:
        line += f"\nAdd its date for reminders: /comply {key} true dd/mm/yyyy"
    return line


def unanswered() -> list[Unanswered]:
    """Checklist items that nobody has answered, most frequent first, for the weekly digest."""
    counts: dict[str, int] = {}
    for one in every_latest():
        for entry in one.entries():
            counts[entry.key] = counts.get(entry.key, 0) + entry.count
    rows = ComplianceItem.objects.in_bulk(counts)
    left = [key for key in counts if key not in rows or not _answered(rows[key])]
    left.sort(key=lambda key: (-counts[key], key))
    return [Unanswered(key, question_text(key), counts[key]) for key in left]


def question(key: str, status: Status, seen: str = "") -> Question:
    buttons = (Button("✅ true", f"c1:{key}"), Button("❌ false", f"c0:{key}"))
    typed = item_of(key).answer is Answer.FIGURE
    text = question_text(key)
    return Question(key, text, status, () if typed else buttons, _how(key), seen)


def status_of(key: str, row: ComplianceItem | None, on: date, asks: Values) -> Status:
    """Our answer on the day a tender closes, held against what it asks for (or what is usual)."""
    if row is None or not _answered(row):
        return Status(UNKNOWN, "unknown: please answer")
    if row.held is None:
        return _figure(key, float(row.number_value), asks)
    if not row.held:
        return Status(NOT_HELD, "false")
    item = item_of(key)
    months = {int(v) for v in asks.get("within_months", set()) if isinstance(v, float)}
    last_day = runs_out(row, min(months, default=FRESH_MONTHS))
    if last_day and last_day < on:
        past = last_day < timezone.localdate()
        when = f"ran out {last_day:%d/%m/%Y}" if past else _too_early(last_day)
        return Status(NOT_HELD, f"true, but it {when}")
    details = []
    if item.dated_by_issue and row.issued_on:
        details.append(f"issued {row.issued_on:%d/%m/%Y}")
    elif last_day:
        details.append(f"valid to {last_day:%d/%m/%Y}")
    elif item.needs_date:
        kind = "issue" if item.dated_by_issue else "expiry"
        details.append(f"{kind} date not recorded: check before submitting")
    if row.text_value:
        details.append(row.text_value)
    if key in _per_bid():
        details.append("made again for every bid: check it for this one")
    return Status(HELD, f"true ({'; '.join(details)})" if details else "true")


def item_name(key: str) -> str:
    known = _sample().get(key)
    return (known and known[0]) or key.replace("_", " ").capitalize()


def question_text(key: str) -> str:
    known = _sample().get(key)
    return known[1] if known else f"Can we meet this: {item_name(key)}?"


def _sample() -> dict[str, tuple[str | None, str]]:
    return {item.key: (item.wording, item.question) for item in definitions().items}


def _per_bid() -> set[str]:
    return {i.key for i in catalogue().items if i.answered_by == "PER_BID"}


def _answered(row: ComplianceItem) -> bool:
    return row.held is not None or row.number_value is not None


def _figure(key: str, ours: float, asks: Values) -> Status:
    names = [name for name in _NEEDED.get(key, ()) if name in asks]
    needed = [v for name in names for v in asks[name] if isinstance(v, float)]
    if not needed:
        return Status(HELD, f"{number(ours)}: compare it with what the tender asks for")
    icon = HELD if ours >= max(needed) else NOT_HELD
    return Status(icon, f"{number(ours)} ({number(max(needed))} needed)")


def _too_early(last_day: date) -> str:
    return f"runs out {last_day:%d/%m/%Y}, before this tender closes"


def _how(key: str) -> str:
    item = item_of(key)
    if item.answer is Answer.FIGURE:
        return f"/comply {key} <figure>"
    return f"/comply {key} true{' dd/mm/yyyy' if item.needs_date else ''} (or false)"
