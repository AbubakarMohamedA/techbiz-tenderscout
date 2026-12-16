"""Read and change the Compliance Register (§12.3). Every change is audited, old → new."""

from __future__ import annotations

import re
from dataclasses import asdict
from datetime import date
from decimal import Decimal
from difflib import get_close_matches

from django.db import transaction
from django.utils import timezone

from tenderscout.audit import save_register_row
from tenderscout.catalogue.store import add_to_register
from tenderscout.compliance.alerts import check_pursued_tenders
from tenderscout.compliance.command import NotClear, parse_status, split_key
from tenderscout.compliance.items import FRESH_MONTHS, ITEMS, item_of, runs_out
from tenderscout.db.models import ComplianceItem

_COMMAND = re.compile(r"\s*/comply(@\w+)?(\s+(?P<arguments>.*))?", re.DOTALL)
HOW_TO = (
    "Nothing was changed. Write it like one of these:\n"
    "/comply TAX_COMPLIANCE true 30/06/2027\n"
    '/comply ICTA_ACCREDITATION true 31/03/2027 "Systems, ICTA 3"\n'
    "/comply ISO_27001 false\n"
    "/comply TURNOVER_AVG_3Y 45000000"
)


def comply(text: str, *, actor: str) -> str:
    """Carry out one `/comply` message and return the reply. `actor` is the role of the sender,
    never a name; the caller has already checked who may send commands (FR-043)."""
    command = _COMMAND.fullmatch(text)
    if command is None:
        raise ValueError("not a /comply command")
    arguments = (command["arguments"] or "").strip()
    if not arguments:
        return list_items()
    try:
        return _one_item(*split_key(arguments), actor)
    except NotClear as error:
        return f"{error}\n{HOW_TO}"


@transaction.atomic
def list_items() -> str:
    """Every item with its status and dates: those of §12.3 first, then the others by key."""
    add_to_register(set(ITEMS))
    rows = ComplianceItem.objects.in_bulk()
    others = sorted(rows.keys() - ITEMS.keys())
    today = timezone.localdate()
    return "\n".join(describe(rows[key], today) for key in [*ITEMS, *others])


@transaction.atomic
def set_status(key: str, rest: str, *, actor: str) -> tuple[str, str]:
    """Replace the whole status of an item that is in the register by what `rest` says. Returns
    its line before and after."""
    today = timezone.localdate()
    status = parse_status(key, item_of(key), rest, today)
    row = ComplianceItem.objects.select_for_update().get(pk=key)
    before = describe(row, today)
    for column, value in asdict(status).items():
        setattr(row, column, value)
    row.updated_by, row.updated_at = actor, timezone.now()
    save_register_row(row, actor=actor)
    check_pursued_tenders(today, [row])
    return before, describe(row, today)


@transaction.atomic
def set_held(key: str, held: bool, *, actor: str) -> tuple[ComplianceItem, str]:
    """Answer true or false with a button (FR-027). The same answer again only confirms it: a
    button cannot give a date, so it must not empty the one that is recorded."""
    row = ComplianceItem.objects.select_for_update().get(pk=key)
    if row.held is held:
        row.updated_by, row.updated_at = actor, timezone.now()
        save_register_row(row, actor=actor)
        return row, describe(row, timezone.localdate())
    _, after = set_status(key, "true" if held else "false", actor=actor)
    row.refresh_from_db()
    return row, after


def describe(row: ComplianceItem, today: date) -> str:
    """One line: ✅ held, ❌ not held or expired, ❓ unknown."""
    details = [row.text_value] if row.text_value else []
    if row.held is None and row.number_value is None:
        return _line("❓", row, ["unknown", *details])
    if row.held is None:
        return _line("✅", row, [_figure(row.number_value), *details])
    if not row.held:
        return _line("❌", row, ["not held", *details])
    if row.number_value is not None:
        details.insert(0, f"limit KES {_figure(row.number_value)}")
    last_day = runs_out(row)
    over = last_day is not None and last_day < today
    return _line("❌" if over else "✅", row, [_held(row, over), *details])


def _one_item(key: str, rest: str, actor: str) -> str:
    add_to_register(set(ITEMS))
    if not ComplianceItem.objects.filter(pk=key).exists():
        return _add(key, actor)
    if not rest:
        row = ComplianceItem.objects.get(pk=key)
        return describe(row, timezone.localdate())
    before, after = set_status(key, rest, actor=actor)
    return f"{after}\nBefore: {before}"


def _add(key: str, actor: str) -> str:
    """A key nobody has used is added as unknown, whatever was answered: it may be a typing
    mistake, and a wrong key must not look like an answer."""
    known = ComplianceItem.objects.values_list("pk", flat=True)
    near = get_close_matches(key, list(known), n=1, cutoff=0.8)
    save_register_row(ComplianceItem(key=key, updated_by=actor), actor=actor)
    question = f" Did you mean {near[0]}?" if near else ""
    return (
        f"{key} is new in the register and was added as unknown.{question} "
        f"If the key is right, send your answer for {key} again."
    )


def _held(row: ComplianceItem, over: bool) -> str:
    item = item_of(row.key)
    if item.dated_by_issue and row.issued_on:
        age = f", more than {FRESH_MONTHS} months old" if over else ""
        return f"held, issued {row.issued_on:%d/%m/%Y}{age}"
    if row.valid_until:
        until = f"{row.valid_until:%d/%m/%Y}"
        return f"EXPIRED {until}" if over else f"held, valid until {until}"
    if not item.needs_date:
        return "held"
    kind = "issue" if item.dated_by_issue else "valid-until"
    return f"held, no {kind} date recorded"


def _line(icon: str, row: ComplianceItem, parts: list[str]) -> str:
    return f"{icon} {row.key}: {', '.join(parts)}"


def _figure(number: Decimal) -> str:
    return f"{number:,.2f}".removesuffix(".00")
