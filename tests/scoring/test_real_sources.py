"""The passages of T03 that the tests use are in the real document, on the pages given. The text is a
third-party document outside Git: only an explicit `GOLDEN_SOURCE_DIR=none` skips this."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from tenderscout.documents.quotes import match_quote
from tests.scoring.tenders import T03_CONTENTS, T03_NOT_USED, T03_TEXT

ROOT = Path(__file__).resolve().parents[2]
_PAGE = re.compile(r"^=== PAGE (\d+)(?: \(OCR\))? ===$", re.MULTILINE)


@pytest.mark.fr("FR-073")
def test_the_passages_of_t03_are_on_their_pages() -> None:
    setting = os.environ.get("GOLDEN_SOURCE_DIR", "")
    if setting == "none":
        pytest.skip("QUOTES NOT CHECKED: GOLDEN_SOURCE_DIR=none (no copy here)")
    folder = Path(setting) if setting else ROOT / "data" / "golden-sources"
    files = sorted((folder / "T03" / "text").glob(f"{T03_TEXT}*"))
    assert len(files) == 1, "T03: point GOLDEN_SOURCE_DIR at the source texts"
    parts = _PAGE.split(files[0].read_text(encoding="utf-8"))
    pages = dict(zip(map(int, parts[1::2]), parts[2::2], strict=True))
    for line in T03_CONTENTS:
        assert match_quote(pages[88], line) == "EXACT"
    assert match_quote(pages[158], T03_NOT_USED) == "EXACT"
