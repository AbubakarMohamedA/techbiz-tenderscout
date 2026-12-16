"""Read and change the role profiles of key staff (§12.3). Which person is PM-1 is known to the
team only. Every change is audited, old → new."""

from __future__ import annotations

import re

from django.db import transaction
from django.utils import timezone

from tenderscout.audit import save_register_row
from tenderscout.compliance.command import NotClear
from tenderscout.compliance.staff_command import (
    Change,
    Degree,
    name_key,
    parse_change,
    split_code,
)
from tenderscout.db.models import StaffProfile

_COMMAND = re.compile(r"\s*/staff(@\w+)?(\s+(?P<arguments>.*))?", re.DOTALL)
HOW_TO = (
    "Write it like one of these:\n"
    '/staff PM-1 "Project Manager" bachelors 12 PMP=true PRINCE2=false available=true\n'
    "/staff PM-1 available=false\n"
    "/staff PM-1 active=false"
)
_DEGREE_WORDS = {
    Degree.NONE: "no degree",
    Degree.DIPLOMA: "Diploma",
    Degree.BACHELORS: "Bachelor's",
    Degree.MASTERS: "Master's",
    Degree.PHD: "PhD",
}


def staff(text: str, *, actor: str) -> str:
    """Carry out one `/staff` message and return the reply. `actor` is the role of the sender,
    never a name; the caller has already checked who may send commands (FR-043)."""
    command = _COMMAND.fullmatch(text)
    if command is None:
        raise ValueError("not a /staff command")
    arguments = (command["arguments"] or "").strip()
    if not arguments:
        return list_profiles()
    try:
        code, rest = split_code(arguments)
        return _change(code, parse_change(rest), actor) if rest else _show(code)
    except NotClear as error:
        return f"{error}\nNothing was changed. {HOW_TO}"


def list_profiles() -> str:
    """One line per profile, by code; those that are retired come last."""
    rows = sorted(StaffProfile.objects.all(), key=_by_code)
    if not rows:
        return f"No staff profiles yet. {HOW_TO}"
    return "\n".join(describe(row) for row in rows)


def describe(row: StaffProfile) -> str:
    """One line: ✅ available, ❌ not available or retired, ❓ not recorded."""
    degree, years = row.highest_degree, row.years_experience
    parts = [
        row.role or "role not recorded",
        _DEGREE_WORDS[Degree(degree)] if degree else "degree not recorded",
        "years not recorded"
        if years is None
        else f"{years} year{'' if years == 1 else 's'}",
    ]
    certificates = sorted((row.certifications or {}).items())
    parts += [f"{name} {'✓' if held else '✗'}" for name, held in certificates]
    icon = "✅"
    if not row.active:
        icon = "❌"
        parts.append("retired")
    elif row.available is None:
        icon = "❓"
        parts.append("availability not recorded")
    elif not row.available:
        icon = "❌"
        parts.append("not available")
    return f"{icon} {row.code}: {', '.join(parts)}"


def _show(code: str) -> str:
    row = StaffProfile.objects.filter(code=code).first()
    return describe(row) if row else f"{code} is not a profile. {HOW_TO}"


@transaction.atomic
def _change(code: str, change: Change, actor: str) -> str:
    row = StaffProfile.objects.select_for_update().filter(code=code).first()
    if row is None:
        if change.role is None or change.degree is None or change.years is None:
            raise NotClear("A new profile needs a role, a degree and years.")
        before = "no profile"
        row = StaffProfile(code=code, available=True, active=True)
    else:
        before = describe(row)
    typed = {
        "role": change.role,
        "highest_degree": change.degree,
        "years_experience": change.years,
        "available": change.available,
        "active": change.active,
    }
    for column, value in typed.items():
        if value is not None:
            setattr(row, column, value)
    row.certifications = _certifications(row.certifications or {}, change)
    row.updated_at = timezone.now()
    save_register_row(row, actor=actor)
    return f"{describe(row)}\nBefore: {before}"


def _certifications(recorded: dict[str, bool], change: Change) -> dict[str, bool]:
    """The recorded ones with the typed answers; a name keeps its first spelling."""
    merged: dict[str, tuple[str, bool | None]] = {
        name_key(name): (name, held) for name, held in recorded.items()
    }
    for key, (typed, held) in change.certificates.items():
        spelling = merged[key][0] if key in merged else typed
        merged[key] = (spelling, held)
    return {name: held for name, held in merged.values() if held is not None}


def _by_code(row: StaffProfile) -> tuple[bool, str, int]:
    """DEV-2 comes before DEV-10."""
    letters, _, number = row.code.partition("-")
    return not row.active, letters, int(number) if number.isdecimal() else 0
