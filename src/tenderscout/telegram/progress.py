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
_NEEDS = re.compile(r"\*\*Depends on:\*\* ([^·\n]+)")
_BOX = re.compile(r"^- \[([ x])\]", re.M)


@dataclass(frozen=True)
class Requirement:
    code: str
    title: str
    status: str
    release: str
    needs: tuple[str, ...] = ()
    ticked: int = 0  # boxes of its checklist
    boxes: int = 0


def _parse(text: str) -> dict[str, Requirement]:
    found = {}
    heads = list(_HEAD.finditer(text))
    ends = [head.start() for head in heads[1:]] + [len(text)][: len(heads)]
    for head, end in zip(heads, ends, strict=True):
        meta = _META.search(text, head.end(), end)
        if meta:
            code, title = head.groups()
            body = text[head.end() : end]
            needs = _NEEDS.search(body)
            boxes = _BOX.findall(body)
            found[code] = Requirement(
                code,
                title,
                meta[1],
                meta[2],
                tuple(re.findall(r"FR-\d{3}", needs[1])) if needs else (),
                boxes.count("x"),
                len(boxes),
            )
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


def _next(items: dict[str, Requirement]) -> Requirement | None:
    """The first one that can start: all it depends on is done."""
    ready = done(items)
    return next(
        (
            item
            for item in items.values()
            if item.status == "TODO" and ready.issuperset(item.needs)
        ),
        None,
    )


def _line(item: Requirement) -> str:
    count = f" ({item.ticked} of {item.boxes})" if item.boxes else ""
    return f"• {item.code} {item.title}{count}"


def summary(items: dict[str, Requirement]) -> str:
    lines = ["🛠 TenderScout build progress", ""]
    if boxes := sum(item.boxes for item in items.values()):
        ticked = sum(item.ticked for item in items.values())
        lines.append(f"Overall: {100 * ticked // boxes}% of the checklist")
    for release in sorted({item.release for item in items.values()}):
        group = [item for item in items.values() if item.release == release]
        ready = sum(item.status == "DONE" for item in group)
        bar = "▓" * (10 * ready // len(group))
        lines.append(f"{release}: {bar:░<10} {ready} of {len(group)} parts done")
    for status, title in (("IN PROGRESS", "Being built now"), ("BLOCKED", "Blocked")):
        group = [item for item in items.values() if item.status == status]
        if group:
            lines += ["", f"{title}:"]
            lines += [_line(item) for item in group]
    if following := _next(items):
        lines += ["", "Next:", f"• {following.code} {following.title}"]
    return "\n".join(lines)
