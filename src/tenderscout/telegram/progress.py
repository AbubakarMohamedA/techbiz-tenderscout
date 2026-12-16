"""Build progress from docs/FR_REGISTER.md (Appendix J.4), for /buildprogress.

Two tracks may build in separate working copies. Each copy has its own register, so an FR counts
as far as the copy that has brought it furthest.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

ORDER = ("TODO", "BLOCKED", "IN PROGRESS", "DONE")
_HEAD = re.compile(r"^##### (FR-\d{3}): (.+)$", re.M)
_META = re.compile(
    r"\*\*Status:\*\* (TODO|IN PROGRESS|DONE|BLOCKED) · \*\*Release:\*\* (R\d)"
)


@dataclass(frozen=True)
class Requirement:
    code: str
    title: str
    status: str
    release: str


def _parse(text: str) -> dict[str, Requirement]:
    found = {}
    heads = list(_HEAD.finditer(text))
    ends = [head.start() for head in heads[1:]] + [len(text)]
    for head, end in zip(heads, ends, strict=True):
        meta = _META.search(text, head.end(), end)
        if meta:
            code, title = head.groups()
            found[code] = Requirement(code, title, meta[1], meta[2])
    return found


def read_registers(paths: Iterable[Path]) -> dict[str, Requirement]:
    merged: dict[str, Requirement] = {}
    for path in paths:
        for code, item in _parse(path.read_text(encoding="utf-8")).items():
            known = merged.get(code)
            if not known or ORDER.index(item.status) > ORDER.index(known.status):
                merged[code] = item
    return merged


def done(items: dict[str, Requirement]) -> set[str]:
    return {code for code, item in items.items() if item.status == "DONE"}


def summary(items: dict[str, Requirement]) -> str:
    lines = ["🛠 TenderScout build progress", ""]
    for release in sorted({item.release for item in items.values()}):
        group = [item for item in items.values() if item.release == release]
        ready = sum(item.status == "DONE" for item in group)
        bar = "▓" * (10 * ready // len(group))
        lines.append(f"{release}: {bar:░<10} {ready} of {len(group)} parts done")
    for status, title in (("IN PROGRESS", "Being built now"), ("BLOCKED", "Blocked")):
        group = [item for item in items.values() if item.status == status]
        if group:
            lines += ["", f"{title}:"]
            lines += [f"• {item.code} {item.title}" for item in group]
    return "\n".join(lines)
