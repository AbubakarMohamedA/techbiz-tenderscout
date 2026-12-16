"""The 15 e-GP packs of the analysed tenders, as downloaded.

They are third-party documents, so Git holds only what was counted in them
(`tests/fixtures/egp/packs.json`, made without the pack reader). `EGP_PACK_DIR` names the folder with
`<e-GP id>_<date>.zip`. If it is missing these tests fail; only an explicit `none` skips them (CI)."""

from __future__ import annotations

import json
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from tenderscout.documents.forms import Form, read_forms
from tenderscout.documents.packs import DocType, Origin, Pack, read_pack

pytestmark = pytest.mark.fr("FR-071")

ROOT = Path(__file__).resolve().parents[2]
EXPECTED: dict[str, Any] = json.loads(
    (ROOT / "tests/fixtures/egp/packs.json").read_text(encoding="utf-8")
)
PACKS = EXPECTED["packs"]


def _pack_folder() -> Path:
    setting = os.environ.get("EGP_PACK_DIR", "")
    if setting == "none":
        pytest.skip("REAL PACKS NOT CHECKED: EGP_PACK_DIR=none (no copy here)")
    return Path(setting) if setting else ROOT / "data" / "egp-packs"


@pytest.fixture(scope="module")
def packs(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Pack]:
    folder = _pack_folder()
    read: dict[str, Pack] = {}
    for number in PACKS:
        found = sorted(folder.glob(f"{number}_*.zip"))
        if len(found) != 1:
            pytest.fail(
                f"REAL PACKS NOT CHECKED: no pack {number} in {folder}; point "
                "EGP_PACK_DIR at the folder with the e-GP zips (README §3)",
                pytrace=False,
            )
        read[number] = read_pack(found[0], tmp_path_factory.mktemp(number))
    return read


@pytest.fixture(scope="module")
def forms(packs: dict[str, Pack]) -> dict[tuple[str, str], list[Form]]:
    return {
        (number, file.member.name): read_forms(file.member.path)
        for number, pack in packs.items()
        for file in pack.files
        if file.member.name.endswith(".xlsx")
    }


def test_every_file_of_the_15_packs_is_labelled(packs: dict[str, Pack]) -> None:
    assert len(packs) == 15
    for number, pack in packs.items():
        expected = PACKS[number]
        books = [f for f in pack.files if f.member.name.endswith(".xlsx")]
        assert len(pack.files) == expected["files"], number
        assert len(books) == expected["workbooks"], number
        for file in pack.files:
            assert file.origin in Origin
            assert file.doc_type in DocType
            assert file.file_type is not None
        assert all(f.form_title for f in books), number
        assert sum(f.doc_type == "TENDER_DOCUMENT" for f in pack.files) == 1, number
        assert any(f.doc_type == "PRICE_SCHEDULE" for f in books), number
        assert any(f.doc_type == "NOTICE" for f in pack.files), number
        assert any(f.doc_type == "TOR" for f in pack.files), number


def test_the_family_and_the_scoring_workbook_of_each_pack(
    packs: dict[str, Pack],
) -> None:
    for number, pack in packs.items():
        assert pack.doc_family == PACKS[number]["family"], number
        has_scores = pack.scoring_workbook is not None
        assert has_scores is PACKS[number]["scored"], number
    assert sum(p.scoring_workbook is not None for p in packs.values()) == 8


def test_real_sheets_are_read_to_their_last_row(
    packs: dict[str, Pack], forms: dict[tuple[str, str], list[Form]]
) -> None:
    for number, rows in EXPECTED["last_rows"].items():
        for title, last in rows.items():
            found = [
                form.last_row
                for (pack, _), sheets in forms.items()
                for form in sheets
                if pack == number and form.title == title
            ]
            assert found == [last], (number, title)


def test_no_filled_in_answer_is_output_from_any_real_form(
    forms: dict[tuple[str, str], list[Form]],
) -> None:
    every = [form for sheets in forms.values() for form in sheets]
    assert len(every) == EXPECTED["sheets"]
    cells = Counter(cell.upper() for f in every for row in f.rows for cell in row)
    for value in EXPECTED["defaults"]:
        assert cells[value] == 0
    assert not [c for c in cells if re.fullmatch(r"(19|20)\d\d(19|20)\d\d", c)]
    defaults = Counter(d.value for form in every for d in form.defaults)
    assert {v: defaults[v] for v in EXPECTED["defaults"]} == EXPECTED["defaults"]
