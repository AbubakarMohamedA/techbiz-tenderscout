"""The Checklist section of one tender: the standard checklist with our answers, what is different
in this tender, and the questions for what is new (§15.10.3).

The differences are stored in `tender_checklist_diff`, and their citations in `citation` under the
anchor `checklist:<key>`. The e-mail (FR-032), the Telegram bot and the draft show the result.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from tenderscout.catalogue.store import add_to_register
from tenderscout.checklists.answers import (
    UNKNOWN,
    Question,
    Status,
    item_name,
    question,
    status_of,
)
from tenderscout.checklists.asked import Asked, Mention, Source, asked_by
from tenderscout.checklists.definitions import definitions
from tenderscout.checklists.show import TIERS, Checklist, Entry, standard
from tenderscout.checklists.usual import differing, phrase, phrases, usual
from tenderscout.db.models import (
    Citation,
    ComplianceItem,
    Tender,
    TenderChecklistDiff,
)
from tenderscout.facts import alert_dates

NEW, NOT_REQUIRED, CHANGED = "NEW", "NOT_REQUIRED", "CHANGED"
LABELS = {NEW: "🆕 New", NOT_REQUIRED: "➖ Not required", CHANGED: "🔁 Changed"}
ANCHOR = "checklist:"


@dataclass(frozen=True)
class Row:
    """One item of the standard checklist."""

    entry: Entry
    status: Status
    asks: str  # what this tender states: "within 3 months"
    compared: bool  # False: the bot's rules cannot find this item in a tender


@dataclass(frozen=True)
class Difference:
    kind: str
    key: str
    item: str
    detail: str
    cited: Source | None = None
    status: Status | None = None  # our answer, for a new item

    @property
    def source(self) -> str:
        return self.cited.as_text() if self.cited else ""

    def as_text(self) -> str:
        line = f"{LABELS[self.kind]}: {self.item}: {self.detail}"
        line += f" [{self.source}]" if self.cited else ""
        answer = self.status
        return line + (f" {answer.icon} {answer.text}" if answer else "")


@dataclass(frozen=True)
class Unrecognised:
    text: str
    source: str


@dataclass
class TenderChecklist:
    title: str
    notes: list[str]
    rows: list[Row] = field(default_factory=list)
    differences: list[Difference] = field(default_factory=list)
    questions: list[Question] = field(default_factory=list)  # new and not answered yet
    unrecognised: list[Unrecognised] = field(default_factory=list)

    def as_text(self) -> str:
        """Plain text. Escape it before use in HTML: it quotes the tender's own words."""
        lines = [self.title, *self.notes]
        for tier in TIERS:
            rows = [_row_text(row) for row in self.rows if row.entry.tier == tier]
            lines += ["", tier.title(), *rows] if rows else []
        if self.differences:
            lines += ["", "What is different in this tender"]
            lines += [one.as_text() for one in self.differences]
        if self.questions:
            lines += ["", "Please answer, once for all tenders"]
            lines += [
                f"{number}. {asked.text} ({asked.how})"
                for number, asked in enumerate(self.questions, start=1)
            ]
        if self.unrecognised:
            lines += ["", "Not recognised: read these before you leave anything out"]
            lines += [f"- {one.text} [{one.source}]" for one in self.unrecognised]
        return "\n".join(lines)


@transaction.atomic
def compare(tender_id: int) -> TenderChecklist:
    """Compare a tender with the newest checklist of its method and replace its stored
    differences. Call it again when its requirements, a checklist or an answer has changed."""
    tender = Tender.objects.select_for_update().get(pk=tender_id)
    checklist, note = standard(tender.method_code)
    entries = checklist.entries() if checklist else []
    standard_keys = {entry.key for entry in entries}
    asked = asked_by(tender, standard_keys)
    view = TenderChecklist(_title(tender, checklist), [note] if note else [])
    view.notes += checklist.notes if checklist else []
    view.notes.append(_what_was_read(asked.read))
    new = [key for key in asked.items if key not in standard_keys]
    add_to_register(set(new))
    register = ComplianceItem.objects.in_bulk([*standard_keys, *new])
    closing = alert_dates([tender_id]).get(tender_id)
    day = timezone.localtime(closing).date() if closing else timezone.localdate()

    for key in new:
        # Answered for an earlier tender: shown as answered, and not asked again.
        status = status_of(key, register[key], day, asked.values(key))
        view.differences.append(_new(key, asked.items[key][0], status))
        if status.icon == UNKNOWN:
            view.questions.append(question(key, status))
    changed = []
    for entry in entries:
        values = asked.values(entry.key)
        normal = usual(entry.key, entry.recorded)
        needs = {name: {value} for name, value in normal.items()} | values
        status = status_of(entry.key, register.get(entry.key), day, needs)
        is_asked = entry.key in asked.items or entry.key in asked.on_portal
        asks = phrases(values) or asked.on_portal.get(entry.key, "")
        compared = is_asked or (asked.read > 0 and _can_be_found(entry.key))
        view.rows.append(Row(entry, status, asks, compared))
        if compared and not is_asked:
            view.differences.append(_not_required(entry, asked))
        if difference := _changed(entry, asked, normal):
            changed.append(difference)
    view.differences += changed
    view.unrecognised = [
        Unrecognised(m.words, m.source.as_text()) for m in asked.unrecognised
    ]
    _store(tender, view.differences, checklist.version if checklist else None)
    return view


def _title(tender: Tender, checklist: Checklist | None) -> str:
    methods = settings.TENDERSCOUT_CONFIG.methods.methods
    method = methods.get(tender.method_code)
    title = f"Method: {method.name if method else 'not known'}."
    if checklist:
        return f"{title} {checklist.title}"
    return (
        f"{title} There is no standard checklist for it: all that is asked for is new."
    )


def _what_was_read(count: int) -> str:
    if not count:
        return "The requirements of this tender have not been read yet: nothing is compared."
    return (
        f"Not required means that none of the {count} requirements read asks for it. Look in the"
        " data sheet and the contract conditions before you leave out a security or an insurance."
    )


def _can_be_found(key: str) -> bool:
    """Whether the catalogue's rules look for this item. If not, its absence says nothing."""
    known = {item.key: item.catalogue for item in definitions().items}
    return known.get(key, True)


def _new(key: str, mention: Mention, status: Status) -> Difference:
    detail = f'"{mention.words}"'
    return Difference(NEW, key, item_name(key), detail, mention.source, status)


def _not_required(entry: Entry, asked: Asked) -> Difference:
    detail = f"Not asked for in this tender (usually in {entry.frequency})"
    said = asked.ruled_out.get(entry.key)
    if said is None:
        return Difference(NOT_REQUIRED, entry.key, entry.item, detail)
    detail += f'. The tender says: "{said.words}"'
    return Difference(NOT_REQUIRED, entry.key, entry.item, detail, said.source)


def _changed(
    entry: Entry, asked: Asked, normal: dict[str, float | str]
) -> Difference | None:
    """The thresholds that differ from the usual ones, cited where the first one is stated."""
    values = asked.values(entry.key)
    names = [n for n in normal if differing(values.get(n, set()), normal[n])]
    if not names:
        return None
    detail = "; ".join(
        f"{phrase(n, values[n])} (usually {phrase(n, {normal[n]})})" for n in names
    )
    first = next(
        mention
        for mention in asked.items[entry.key]
        if any(differing(mention.values.get(n, set()), normal[n]) for n in names)
    )
    return Difference(CHANGED, entry.key, entry.item, detail, first.source)


def _store(tender: Tender, differences: list[Difference], version: int | None) -> None:
    TenderChecklistDiff.objects.filter(tender=tender).delete()
    Citation.objects.filter(tender=tender, anchor__startswith=ANCHOR).delete()
    for one in differences:
        cited = one.cited if one.cited and one.cited.document else None
        TenderChecklistDiff.objects.create(
            tender=tender,
            item_key=one.key,
            diff_type=one.kind,
            detail=one.detail,
            citation=_citation(tender, one.key, cited) if cited else None,
            checklist_version=version,
        )


def _citation(tender: Tender, key: str, cited: Source) -> Citation:
    return Citation.objects.create(
        tender=tender,
        anchor=f"{ANCHOR}{key}",
        document=cited.document,
        pdf_page=cited.page,
        clause=cited.clause,
        snippet=cited.snippet,
        verified=cited.doubt is None,
    )


def _row_text(row: Row) -> str:
    line = f"{row.status.icon} {row.entry.item}: {row.status.text}"
    line += f" · this tender: {row.asks}" if row.asks else ""
    return line if row.compared else f"{line} · not looked for in this tender"
