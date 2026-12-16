"""The quotes the other tests use are in the real documents, on the page given. The texts are
third-party documents outside Git: `GOLDEN_SOURCE_DIR` names them, and only an explicit `none`
skips this."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from tenderscout.documents.quotes import match_quote
from tests.facts.tenders import ALL_STATED, Stated

pytestmark = pytest.mark.fr("FR-072")

ROOT = Path(__file__).resolve().parents[2]
_PAGE = re.compile(r"^=== PAGE (\d+)(?: \(OCR\))? ===$", re.MULTILINE)


@pytest.mark.parametrize("stated", ALL_STATED, ids=lambda s: f"{s.tid}-{s.source}")
def test_the_quote_is_on_its_page(stated: Stated) -> None:
    setting = os.environ.get("GOLDEN_SOURCE_DIR", "")
    if setting == "none":
        pytest.skip("QUOTES NOT CHECKED: GOLDEN_SOURCE_DIR=none (no copy here)")
    folder = Path(setting) if setting else ROOT / "data" / "golden-sources"
    files = sorted((folder / stated.tid / "text").glob(f"{stated.text}*"))
    assert len(files) == 1, f"{stated.tid} {stated.text}: point GOLDEN_SOURCE_DIR there"
    parts = _PAGE.split(files[0].read_text(encoding="utf-8"))
    pages = dict(zip(map(int, parts[1::2]), parts[2::2], strict=True))
    assert match_quote(pages[stated.page], stated.snippet) == "EXACT"
