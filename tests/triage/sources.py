"""The analysed tenders' texts as passages, labelled as the pack reader labels their files (FR-071).

The texts are third-party documents outside Git: `GOLDEN_SOURCE_DIR` names them, and only an
explicit `none` skips the tests that need them. Held-back tenders are read only to measure the bot,
never to write its rules (tests/golden/README.md)."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from tenderscout.evaluation.fixtures import load_fixture
from tenderscout.facts import SourceKind
from tenderscout.methods import Passage

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "tests" / "golden"
RECORDINGS = GOLDEN / "recordings"
BUILD = json.loads((GOLDEN / "split.json").read_text())["build"]
_PAGE = re.compile(r"^=== PAGE (\d+)(?: \(OCR\))? ===$", re.MULTILINE)
# e-GP file names: the PE's own scope and invitation, PPRA's standard uploads, the generated document.
_TOR = re.compile(r"^Schedule_of_Requirement_Document_by_PE|terms_of_reference", re.I)
_INVITATION = re.compile(r"^Document_by_PE_INVITATION|invitation", re.I)
_GENERATED = re.compile(r"^\d{5}-")


def expected(tid: str) -> Mapping[str, Any]:
    """The analysis of one tender; held-back ones are loaded for measuring only."""
    return load_fixture(GOLDEN, tid, include_held_back=True).document


def title(tid: str) -> str:
    value: str = expected(tid)["identity"]["title"]["value"]
    return value


def recorded_requirements(tid: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = json.loads(
        (RECORDINGS / f"{tid}.json").read_text(encoding="utf-8")
    )["requirements"]
    return rows


def _folder(tid: str) -> Path:
    setting = os.environ.get("GOLDEN_SOURCE_DIR", "")
    if setting == "none":
        pytest.skip("TRIAGE NOT CHECKED ON REAL TEXTS: GOLDEN_SOURCE_DIR=none")
    folder = (Path(setting) if setting else ROOT / "data" / "golden-sources") / tid
    assert (folder / "text").is_dir(), f"{tid}: point GOLDEN_SOURCE_DIR at the texts"
    return folder / "text"


def _source(name: str, page: int) -> SourceKind:
    if name.startswith("Document_Upload_By_PPRA"):
        return SourceKind.TEMPLATE
    if _TOR.search(name):
        return SourceKind.TOR
    if _INVITATION.search(name):
        return SourceKind.INVITATION
    if _GENERATED.match(name) and page == 1:
        return SourceKind.EGP_COVER
    return SourceKind.TENDER_DOCUMENT


def passages(tid: str) -> list[Passage]:
    found = []
    for path in sorted(_folder(tid).glob("*.txt")):
        parts = _PAGE.split(path.read_text(encoding="utf-8"))
        pages = (
            zip(map(int, parts[1::2]), parts[2::2], strict=True)
            if len(parts) > 1
            else [(1, parts[0])]
        )
        found += [
            Passage(text, _source(path.name, page), page=page) for page, text in pages
        ]
    return found
