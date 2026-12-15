"""Turns the tender analyses into golden fixtures (BOT-REQUIREMENTS-DELTA.md §7.2).

Each `analysis.json` is copied unchanged except for two things: contact details are removed,
because they may not be in Git, and the fields for a person's check are added, empty. Next to the
fixtures it records the SHA-256 of every cited source text and the numbers to check by hand.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tenderscout.evaluation.fixtures import (
    EXPECTED,
    load_fixture,
    load_split,
    read_json,
)
from tenderscout.evaluation.model import Fixture, Requirement
from tenderscout.evaluation.numbers import LISTED, unstated, unstated_in
from tenderscout.evaluation.sources import (
    HASHES,
    SourceFolder,
    citations,
    redact,
    sha256,
)


class ImportRefused(Exception):
    """The import would lose something, or there is nothing to import."""


def import_analyses(analyses: Path, sources: SourceFolder, golden: Path) -> list[str]:
    paths = {
        tid: path
        for tid in load_split(golden)
        if (path := analyses / tid / "analysis.json").is_file()
    }
    if not paths:
        raise ImportRefused(f"no <TID>/analysis.json in {analyses}")
    _refuse_checked(golden, list(paths))
    hashes: dict[str, Any] = {}
    numbers: dict[str, Any] = {}
    for tid, path in paths.items():
        data = _without_contacts(read_json(path))
        data |= {"verified_by": None, "verified_on": None}
        _write(golden / tid / EXPECTED, data)
        fixture = load_fixture(golden, tid, include_held_back=True)
        hashes[tid] = _hashes(fixture, sources)
        numbers[tid] = _numbers(fixture, sources)
    _write(golden / HASHES, hashes)
    _write(golden / LISTED, numbers)
    return list(paths)


def _refuse_checked(golden: Path, tids: list[str]) -> None:
    for tid in tids:
        path = golden / tid / EXPECTED
        if path.is_file() and read_json(path).get("verified_by"):
            raise ImportRefused(f"{tid} was checked by a person: nothing was imported")


def _without_contacts(node: Any) -> Any:
    if isinstance(node, str):
        return redact(node)
    if isinstance(node, dict):
        return {key: _without_contacts(value) for key, value in node.items()}
    if isinstance(node, list):
        return [_without_contacts(value) for value in node]
    return node


def _hashes(fixture: Fixture, sources: SourceFolder) -> dict[str, str]:
    files = sorted({cite["file"] for _, cite in citations(fixture.document)})
    found = {name: sources.path(fixture.tid, name) for name in files}
    if missing := [name for name, path in found.items() if path is None]:
        raise ImportRefused(f"{fixture.tid}: no source text {', '.join(missing)}")
    return {name: sha256(path) for name, path in found.items() if path}


def _numbers(fixture: Fixture, sources: SourceFolder) -> list[dict[str, Any]]:
    return [
        {
            "code": r.code,
            "lot_no": r.lot_no,
            "key": key,
            "value": number,
            "found": _where(fixture.tid, r, number, sources),
        }
        for r in fixture.requirements
        for key, number in unstated_in(r)
    ]


def _where(tid: str, r: Requirement, number: Any, sources: SourceFolder) -> str:
    """PAGE: elsewhere on the cited page (or sheet). NOT_FOUND: calculated or wrong."""
    if r.citation is None:
        return "NOT_FOUND"
    text = sources.page_text(tid, r.citation.file, r.citation.page)
    return "NOT_FOUND" if unstated(number, text) else "PAGE"


def _write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=1)
    path.write_text(text + "\n", encoding="utf-8")
