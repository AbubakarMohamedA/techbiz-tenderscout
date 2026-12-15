"""Helpers for the evaluation tests: the golden folder, the source packs and made-up answers."""

from __future__ import annotations

import json
import os
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from tenderscout.evaluation.fixtures import load_fixtures
from tenderscout.evaluation.model import Fixture, Requirement
from tenderscout.evaluation.sources import SourceFolder, SourcesMissing

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "tests" / "golden"
SAMPLE = "T15"  # a small tender that is not held back
RECORDS = ("schema.json", "split.json", "sources.json", "numbers_to_check.json")


@pytest.fixture(scope="session")
def golden() -> tuple[Fixture, ...]:
    """All 21 fixtures, the held-back ones too: these tests are an evaluation."""
    return load_fixtures(GOLDEN, include_held_back=True)


@pytest.fixture(scope="session")
def by_tid(golden: tuple[Fixture, ...]) -> dict[str, Fixture]:
    return {fixture.tid: fixture for fixture in golden}


@pytest.fixture(scope="session")
def sources() -> SourceFolder:
    """The source texts. If they are missing the test fails. Only an explicit `none` skips it
    (CI has no copy: third-party documents are not in Git), and the skip says so."""
    setting = os.environ.get("GOLDEN_SOURCE_DIR", "")
    if setting == "none":
        pytest.skip("CITATIONS NOT CHECKED: GOLDEN_SOURCE_DIR=none (no source packs)")
    folder = Path(setting) if setting else ROOT / "data" / "golden-sources"
    try:
        return SourceFolder(folder)
    except SourcesMissing as error:
        pytest.fail(f"CITATIONS NOT CHECKED: {error}", pytrace=False)


@pytest.fixture
def copy_of_golden(tmp_path: Path) -> Path:
    """A folder with one real fixture (the sample) that a test may spoil."""
    folder = tmp_path / "golden"
    shutil.copytree(GOLDEN / SAMPLE, folder / SAMPLE)
    for name in RECORDS:
        shutil.copy(GOLDEN / name, folder / name)
    return folder


def edit(folder: Path, change: Callable[[dict[str, Any]], object]) -> None:
    path = folder / SAMPLE / "expected.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data), encoding="utf-8")


def as_answer(requirement: Requirement) -> dict[str, Any]:
    cite = requirement.citation
    assert cite is not None
    return {
        "stage": requirement.stage,
        "code": requirement.code,
        "requirement_type": requirement.requirement_type,
        "text": requirement.text,
        "normalised": dict(requirement.normalised),
        "lot_no": requirement.lot_no,
        "source_document": cite.file,
        "source_page": cite.page,
        "source_sheet": cite.sheet,
        "source_snippet": cite.snippet,
        "computed": sorted(requirement.normalised),
    }


def perfect_answer(fixture: Fixture) -> dict[str, Any]:
    return {
        "tid": fixture.tid,
        "method_code": fixture.method_code,
        "is_software": fixture.is_software,
        "requirements": [as_answer(r) for r in fixture.requirements],
    }


def record(folder: Path, *answers: dict[str, Any]) -> Path:
    """Write recorded answers, one file per tender, as a live run would leave them."""
    folder.mkdir(parents=True, exist_ok=True)
    for answer in answers:
        path = folder / f"{answer['tid']}.json"
        path.write_text(json.dumps(answer), encoding="utf-8")
    return folder
