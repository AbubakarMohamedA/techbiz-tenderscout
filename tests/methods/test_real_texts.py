"""The documents of the analysed build tenders name their method as the fixtures say, with no portal
field. The texts are third-party documents outside Git: `GOLDEN_SOURCE_DIR` names them, and only an
explicit `none` skips this. Held-back tenders are not read (tests/golden/README.md)."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest

from tenderscout.facts import SourceKind
from tenderscout.methods import Passage, identify

pytestmark = pytest.mark.fr("FR-021")

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "tests" / "golden"
_PAGE = re.compile(r"^=== PAGE (\d+)(?: \(OCR\))? ===$", re.MULTILINE)
# T06's document is headed "Tender document"; only the portal says it is a request for proposals.
FIELD_ONLY = {"T06"}
BUILD = [
    t
    for t in json.loads((GOLDEN / "split.json").read_text())["build"]
    if t not in FIELD_ONLY
]


def _folder() -> Path:
    setting = os.environ.get("GOLDEN_SOURCE_DIR", "")
    if setting == "none":
        pytest.skip("METHODS NOT CHECKED ON REAL TEXTS: GOLDEN_SOURCE_DIR=none")
    return Path(setting) if setting else ROOT / "data" / "golden-sources"


def _source(name: str, page: int) -> SourceKind:
    """As the pack reader labels e-GP files (FR-071): PPRA's uploads are templates, and page 1 of
    the generated tender document is the cover."""
    if name.startswith("Document_Upload_By_PPRA"):
        return SourceKind.TEMPLATE
    if re.match(r"\d{5}-", name) and page == 1:
        return SourceKind.EGP_COVER
    return SourceKind.TENDER_DOCUMENT


def _passages(folder: Path) -> list[Passage]:
    found = []
    for path in sorted(folder.glob("*.txt")):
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


@pytest.mark.parametrize("tid", BUILD)
def test_build_tender_documents_give_the_fixture_method(tid: str) -> None:
    expected = json.loads((GOLDEN / tid / "expected.json").read_text())["identity"][
        "method"
    ]
    folder = _folder() / tid / "text"
    assert folder.is_dir(), f"{tid}: point GOLDEN_SOURCE_DIR at the source texts"

    assert identify(None, _passages(folder)).code == expected
