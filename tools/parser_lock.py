"""Writes requirements-parser.txt: the part of requirements.txt that the parser container installs
(FR-048, ADR 0052). tools/lock.sh runs it.

It takes the packages that open documents, and what they need according to the lockfile's own
"# via" comments, with the same versions and hashes. Clients of our services stay out.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARSERS = {"pymupdf", "ocrmypdf", "openpyxl", "defusedxml", "olefile"}
_PIN = re.compile(r"^(?=[A-Za-z0-9][A-Za-z0-9._-]*==)", re.M)
_PARENT = re.compile(r"^    # +(?:via +)?([a-z0-9][a-z0-9._-]*)", re.M)


def parser_lock(lockfile: str) -> str:
    pins = {pin.split("==")[0]: pin for pin in _PIN.split(lockfile)[1:]}
    if missing := PARSERS - pins.keys():
        raise SystemExit(f"not in requirements.txt: {sorted(missing)}")
    parents = {name: set(_PARENT.findall(pin)) for name, pin in pins.items()}
    wanted = set(PARSERS)
    while more := {name for name in pins if parents[name] & wanted} - wanted:
        wanted |= more
    return "".join(pin for name, pin in pins.items() if name in wanted)


if __name__ == "__main__":
    text = parser_lock((ROOT / "requirements.txt").read_text())
    (ROOT / "requirements-parser.txt").write_text(text)
