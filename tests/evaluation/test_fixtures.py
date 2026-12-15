"""The 21 fixtures are well formed, cite text that exists, and state numbers with a source."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from tenderscout.evaluation.fixtures import load_fixture, load_fixtures
from tenderscout.evaluation.model import Fixture, FixtureError, HeldBackError
from tenderscout.evaluation.numbers import check_numbers, load_accepted, unstated
from tenderscout.evaluation.sources import (
    CONTACT,
    SourceFolder,
    SourcesMissing,
    check_citations,
)
from tests.evaluation.conftest import GOLDEN, SAMPLE, edit

pytestmark = pytest.mark.fr("FR-075")

ALL = [f"T{n:02}" for n in range(1, 22)]
HELD_BACK = ["T03", "T05", "T10", "T12", "T14", "T18", "T21"]


def test_every_fixture_matches_its_schema(golden: tuple[Fixture, ...]) -> None:
    assert [f.tid for f in golden] == ALL
    assert sum(len(f.requirements) for f in golden) == 2192
    assert sum(len(f.mandatory) for f in golden) == 540


def test_every_citation_is_found_in_the_source(
    golden: tuple[Fixture, ...], sources: SourceFolder
) -> None:
    results = [check_citations(fixture, sources, GOLDEN) for fixture in golden]
    assert [p for result in results for p in result.problems] == []
    assert sum(result.total for result in results) > 5000


def test_a_fixture_that_breaks_the_schema_is_refused(copy_of_golden: Path) -> None:
    edit(copy_of_golden, lambda d: d["identity"].pop("method"))
    with pytest.raises(FixtureError, match=rf"{SAMPLE}.*identity.*method"):
        load_fixture(copy_of_golden, SAMPLE)


def test_a_missing_unreadable_or_unlisted_fixture_is_an_error(
    copy_of_golden: Path,
) -> None:
    with pytest.raises(FixtureError, match="T01"):
        load_fixtures(copy_of_golden)
    with pytest.raises(FixtureError, match="T99"):
        load_fixture(copy_of_golden, "T99")
    (copy_of_golden / SAMPLE / "expected.json").write_text("{ not json")
    with pytest.raises(FixtureError, match=SAMPLE):
        load_fixture(copy_of_golden, SAMPLE)


def test_a_fixture_in_the_wrong_folder_is_an_error(copy_of_golden: Path) -> None:
    edit(copy_of_golden, lambda d: d.update(tid="T16"))
    with pytest.raises(FixtureError, match="T16"):
        load_fixture(copy_of_golden, SAMPLE)


def _small_sources(folder: Path, text: str) -> SourceFolder:
    (folder / SAMPLE / "text").mkdir(parents=True)
    (folder / SAMPLE / "text" / "a.txt").write_text(text, encoding="utf-8")
    return SourceFolder(folder)


PAGES = (
    "=== PAGE 1 ===\nTender security of KES 500,000\n"
    "=== PAGE 2 (OCR) ===\nWrite to bids@example.go.ke today\n"
    "=== PAGE 3 ===\nNothing\n"
    "=== PAGE 4 ===\nLast page\n"
)


@pytest.mark.parametrize(
    ("page", "snippet", "expected"),
    [
        (1, "tender  SECURITY of KES 500,000", "EXACT"),
        (2, "Tender security of KES", "ADJACENT"),
        (4, "Tender security of KES", "NOT_FOUND"),
        (1, "Tender security of KES 600,000", "NOT_FOUND"),  # one changed digit
        (1, "Tender security of KES 50", "NOT_FOUND"),  # a cut number
        (9, "Last page", "NOT_FOUND"),
        (None, "Last page", "EXACT"),
        (1, " ... ", "NOT_FOUND"),
        (2, f"Write to {CONTACT} today", "EXACT"),  # removed here, still in the source
    ],
)
def test_a_citation_is_looked_for_on_its_own_page(
    tmp_path: Path, page: int | None, snippet: str, expected: str
) -> None:
    sources = _small_sources(tmp_path, PAGES)
    assert sources.find(SAMPLE, "a.txt", page, snippet) == expected


def test_a_file_outside_the_tender_folder_is_never_read(tmp_path: Path) -> None:
    sources = _small_sources(tmp_path / "packs", PAGES)
    (tmp_path / "secret.txt").write_text("private words here")
    for name in ("../../../secret.txt", str(tmp_path / "secret.txt"), "other.txt"):
        assert sources.find(SAMPLE, name, None, "private words") == "NOT_FOUND"


def test_missing_source_packs_are_reported_loudly(tmp_path: Path) -> None:
    with pytest.raises(SourcesMissing, match="GOLDEN_SOURCE_DIR"):
        SourceFolder(tmp_path / "nowhere")
    (tmp_path / "empty").mkdir()
    with pytest.raises(SourcesMissing, match="no tender"):
        SourceFolder(tmp_path / "empty")


def test_changed_or_missing_source_text_is_reported(
    tmp_path: Path, by_tid: dict[str, Fixture]
) -> None:
    sources = _small_sources(tmp_path, "something else")
    result = check_citations(by_tid[SAMPLE], sources, GOLDEN)
    assert any("missing" in p for p in result.problems)

    hashes = json.loads((GOLDEN / "sources.json").read_text(encoding="utf-8"))
    name = next(iter(hashes[SAMPLE]))
    (tmp_path / SAMPLE / "text" / name).write_text("changed")
    result = check_citations(by_tid[SAMPLE], SourceFolder(tmp_path), GOLDEN)
    assert any(name in p and "changed" in p for p in result.problems)
    assert any("not found" in p for p in result.problems)


def test_every_number_is_stated_or_listed_for_a_person(
    golden: tuple[Fixture, ...],
) -> None:
    accepted = load_accepted(GOLDEN)
    assert [p for f in golden for p in check_numbers(f, accepted)] == []


def test_a_wrong_number_fails_the_number_check(copy_of_golden: Path) -> None:
    accepted = load_accepted(GOLDEN)
    fixture = load_fixture(copy_of_golden, SAMPLE)
    assert check_numbers(fixture, accepted) == []
    numbers = [
        (index, key)
        for index, requirement in enumerate(fixture.requirements)
        for key, value in requirement.normalised.items()
        if type(value) is int
    ]
    assert numbers
    for index, key in numbers:

        def spoil(data: dict[str, Any], by: int, i: int = index, k: str = key) -> None:
            data["requirements"][i]["normalised"][k] += by

        edit(copy_of_golden, lambda d: spoil(d, 777))  # noqa: B023 - called at once
        problems = check_numbers(load_fixture(copy_of_golden, SAMPLE), accepted)
        code = fixture.requirements[index].code
        assert any(SAMPLE in p and code in p and key in p for p in problems)
        edit(copy_of_golden, lambda d: spoil(d, -777))  # noqa: B023 - called at once


def test_a_listed_number_that_is_gone_is_reported(by_tid: dict[str, Fixture]) -> None:
    accepted = {SAMPLE: [*load_accepted(GOLDEN)[SAMPLE], ("X1", "ALL", "count", 4)]}
    assert any("X1" in p for p in check_numbers(by_tid[SAMPLE], accepted))


@pytest.mark.parametrize(
    ("value", "snippet"),
    [
        (500000, "Tender security of KES 500,000"),
        (5000000, "not less than KES 5 million"),
        (5000000, "not less than KES 5M each"),
        (3, "At least three (3) similar assignments"),
        (3, "at least three similar assignments"),
        (0.8, "technical weight 80%"),
        ("2025-01-01", "dated not earlier than 1st January 2025"),
        ("2026-12-17T11:00:00+03:00", "17/12/2026 11:00"),
        ([335, 336], "335 or 336 days"),
        ("ICTA 4", "ICTA 4 certificate"),
        (True, "no number at all"),
        (None, "no number at all"),
        ("as published", "no number at all"),
    ],
)
def test_numbers_stated_in_the_snippet_are_accepted(value: Any, snippet: str) -> None:
    assert unstated(value, snippet) == []


@pytest.mark.parametrize(
    ("value", "snippet"),
    [
        (600000, "Tender security of KES 500,000"),
        (5, "At least three (3) similar assignments"),
        ("2025-02-01", "dated not earlier than 1st January 2025"),
        ("2025-01-02", "dated not earlier than 1st January 2025"),
        ({"a": [1, 2]}, "only 1 here"),
        ("ICTA 4", "ICTA 3 certificate"),
    ],
)
def test_numbers_not_in_the_snippet_are_reported(value: Any, snippet: str) -> None:
    assert len(unstated(value, snippet)) == 1


def test_no_contact_details_in_the_golden_folder() -> None:
    """Contacts stay out of Git, also the published ones (README §4.4)."""
    patterns = (
        re.compile(r"[\w.+-]+@[\w-]+\.\w"),
        re.compile(r"\+254[\d ]{6}|\b0\d{2,3}[ -]?\d{6,7}\b"),
        re.compile(r"\b(?:mr|mrs|ms|dr|prof)\. [a-z]+ [a-z]+", re.IGNORECASE),
    )
    files = sorted(GOLDEN.rglob("*.json"))
    assert len(files) >= len(ALL)
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert [p.findall(text) for p in patterns] == [[], [], []], path


def test_held_back_tenders_are_not_given_to_prompt_work() -> None:
    build = load_fixtures(GOLDEN)
    assert [f.tid for f in build] == [t for t in ALL if t not in HELD_BACK]
    assert not any(f.held_back for f in build)
    for tid in HELD_BACK:
        with pytest.raises(HeldBackError, match=tid):
            load_fixture(GOLDEN, tid)
    assert load_fixture(GOLDEN, "T21", include_held_back=True).held_back


def test_the_golden_folder_says_what_is_held_back() -> None:
    readme = (GOLDEN / "README.md").read_text(encoding="utf-8")
    assert [tid for tid in HELD_BACK if tid not in readme] == []


def test_code_search_skips_the_held_back_tenders() -> None:
    lines = (GOLDEN / ".ignore").read_text(encoding="utf-8").splitlines()
    assert [tid for tid in HELD_BACK if f"/{tid}/" not in lines] == []
    assert "/numbers_to_check.json" in lines  # it quotes values of every tender
