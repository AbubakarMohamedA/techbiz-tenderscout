"""
Module name   : check_l10n
Purpose       : Localisation gate: every user-facing string exists in English and Kiswahili.
Description   : Collects every string marked for translation in src/ (calls to _, gettext,
                gettext_lazy, pgettext with a literal argument) and checks the Kiswahili
                catalogue: each string has a non-empty translation that differs from the
                English, no entry is fuzzy, no entry is stale (in the catalogue but no longer
                in the code), and the django.mo that `django-admin compilemessages` (GNU
                gettext's msgfmt) built carries every translation of its .po, so a missing or
                stale .mo fails (3D §4.8, §5.3.9, §7.1; KIT-CONVENTIONS §1 item 6). The .mo is
                build output, not committed (ADR 0003 item 5). Exit status 1 on any problem.
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 L10N-01     Requirements : REQ-TBD
Unit tests    : src/common/tests/test_units.py (UT-030, UT-032..UT-034, UT-181)
Hard-coding approval : none
Sample execute: (cd src && ../.venv/bin/django-admin compilemessages) && .venv/bin/python tools/check_l10n.py

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
2026-12-13 | R23    | CR-0001   | Review 57 | PO parser moved in; .mo built by compilemessages, checked here
"""

from __future__ import annotations

import ast
import gettext
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOGUES = sorted((ROOT / "src").glob("*/locale/*/LC_MESSAGES/django.po"))
MARKERS = {"_", "gettext", "gettext_lazy", "pgettext", "pgettext_lazy", "ngettext"}
COMPILE_HINT = (
    "run `cd src && ../.venv/bin/django-admin compilemessages` (needs GNU gettext)"
)


@dataclass(frozen=True)
class Entry:
    msgid: str
    msgstr: str
    fuzzy: bool


class _PoReader:
    """State machine over PO lines: msgid, msgstr, continued strings, fuzzy flags."""

    def __init__(self) -> None:
        self.entries: list[Entry] = []
        self.parts: dict[str, str] = {}
        self.target = ""
        self.fuzzy = False

    def flush(self) -> None:
        if "id" in self.parts and "str" in self.parts:
            self.entries.append(Entry(self.parts["id"], self.parts["str"], self.fuzzy))
        self.parts, self.fuzzy = {}, False

    def feed(self, line: str) -> None:
        if line.startswith("#,") and "fuzzy" in line:
            self.flush()
            self.fuzzy = True
        elif not line or line.startswith("#"):
            return
        elif line.startswith(("msgid ", "msgstr ")):
            keyword, literal = line.split(" ", 1)
            self.target = "id" if keyword == "msgid" else "str"
            if self.target == "id" and "id" in self.parts:
                self.flush()  # a new entry without a flag line before it
            self.parts[self.target] = ast.literal_eval(literal)
        elif line.startswith('"') and self.target in self.parts:
            self.parts[self.target] += ast.literal_eval(line)
        else:
            raise ValueError(f"unsupported PO line: {line[:40]}")


def parse_po(text: str) -> list[Entry]:
    """Entries in file order; the header (msgid "") is included."""
    reader = _PoReader()
    for raw in text.splitlines():
        reader.feed(raw.strip())
    reader.flush()
    return reader.entries


def marked_strings(root: Path) -> set[str]:
    found: set[str] = set()
    for path in root.rglob("*.py"):
        if "tests" in path.parts:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in MARKERS
                and node.args
                and isinstance(node.args[-1], ast.Constant)
                and isinstance(node.args[-1].value, str)
            ):
                found.add(node.args[-1].value)
    return found


def problems_for(code: set[str], po_text: str) -> list[str]:
    entries = {e.msgid: e for e in parse_po(po_text) if e.msgid}
    problems = [f"missing: {s[:50]!r}" for s in sorted(code - entries.keys())]
    problems += [f"stale: {s[:50]!r}" for s in sorted(entries.keys() - code)]
    for msgid, entry in sorted(entries.items()):
        if entry.fuzzy:
            problems.append(f"fuzzy: {msgid[:50]!r}")
        if not entry.msgstr.strip() or entry.msgstr == msgid:
            problems.append(f"untranslated: {msgid[:50]!r}")
    return problems


def mo_problems(po_text: str, mo: Path) -> list[str]:
    """The compiled catalogue Django loads must carry every translated, non-fuzzy .po entry."""
    if not mo.is_file():
        return [f"{mo.name} not built: {COMPILE_HINT}"]
    with mo.open("rb") as handle:
        compiled = gettext.GNUTranslations(handle)
    return [
        f"{mo.name} stale for {e.msgid[:50]!r}: {COMPILE_HINT}"
        for e in parse_po(po_text)
        if e.msgid
        and e.msgstr
        and not e.fuzzy
        and compiled.gettext(e.msgid) != e.msgstr
    ]


def main() -> int:
    code = marked_strings(ROOT / "src")
    bad = 0
    if not CATALOGUES:
        print("Localisation: no Kiswahili catalogue found")
        return 1
    for po in CATALOGUES:
        text = po.read_text(encoding="utf-8")
        for problem in problems_for(code, text) + mo_problems(
            text, po.with_suffix(".mo")
        ):
            print(f"Localisation: {po.relative_to(ROOT)}: {problem}")
            bad = 1
    if not bad:
        print(
            f"Localisation: OK ({len(code)} strings, en + sw; compiled catalogue current)"
        )
    return bad


if __name__ == "__main__":
    sys.exit(main())
