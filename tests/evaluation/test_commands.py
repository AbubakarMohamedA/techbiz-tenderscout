"""The two commands: import the analyses into tests/golden, and evaluate (`make evaluate`)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from tenderscout.evaluation.__main__ import main
from tenderscout.evaluation.fixtures import load_fixture
from tenderscout.evaluation.importer import ImportRefused, import_analyses
from tenderscout.evaluation.model import Fixture
from tenderscout.evaluation.numbers import load_accepted
from tenderscout.evaluation.sources import CONTACT, SourceFolder
from tests.evaluation.conftest import GOLDEN, SAMPLE, edit, perfect_answer, record

pytestmark = pytest.mark.fr("FR-075")

SNIPPET = "Send questions to Mr. John Example, bids@example.go.ke, within 14 days"


@pytest.fixture
def analyses(tmp_path: Path) -> Path:
    """One analysis in which every citation is the same made-up sentence."""
    data = json.loads((GOLDEN / SAMPLE / "expected.json").read_text(encoding="utf-8"))
    del data["verified_by"], data["verified_on"]

    def replace(node: Any) -> None:
        if isinstance(node, dict):
            if "snippet" in node:
                node.update(file="a.txt", page=1, snippet=SNIPPET)
            for value in node.values():
                replace(value)
        elif isinstance(node, list):
            for value in node:
                replace(value)

    replace(data)
    data["requirements"] = data["requirements"][:1]
    data["requirements"][0]["normalised"] = {"days": 14, "count": 3, "rows": 9}
    data["submission"]["address"]["value"] = "Mr. John Example, tel. 0700 000000"
    folder = tmp_path / "analysis" / SAMPLE
    folder.mkdir(parents=True)
    (folder / "analysis.json").write_text(json.dumps(data), encoding="utf-8")
    return folder.parent


@pytest.fixture
def packs(tmp_path: Path) -> Path:
    text = tmp_path / "packs" / SAMPLE / "text"
    text.mkdir(parents=True)
    (text / "a.txt").write_text(f"=== PAGE 1 ===\n{SNIPPET}\nSee 3 forms.\n")
    return tmp_path / "packs"


@pytest.fixture
def target(tmp_path: Path) -> Path:
    folder = tmp_path / "golden"
    folder.mkdir()
    for name in ("schema.json", "split.json"):
        shutil.copy(GOLDEN / name, folder / name)
    return folder


def test_import_removes_contacts_and_leaves_the_check_empty(
    analyses: Path, packs: Path, target: Path
) -> None:
    assert import_analyses(analyses, SourceFolder(packs), target) == [SAMPLE]
    text = (target / SAMPLE / "expected.json").read_text(encoding="utf-8")
    for private in ("example.go.ke", "John Example", "0700 000000"):
        assert private not in text
    assert CONTACT in text
    fixture = load_fixture(target, SAMPLE)
    assert (fixture.verified_by, fixture.verified_on) == (None, None)

    hashes = json.loads((target / "sources.json").read_text(encoding="utf-8"))
    assert list(hashes[SAMPLE]) == ["a.txt"]
    assert len(hashes[SAMPLE]["a.txt"]) == 64


def test_import_lists_the_numbers_a_person_must_check(
    analyses: Path, packs: Path, target: Path
) -> None:
    import_analyses(analyses, SourceFolder(packs), target)
    code = load_fixture(target, SAMPLE).requirements[0].code
    listed = load_accepted(target)[SAMPLE]
    assert listed == [(code, "ALL", "count", 3), (code, "ALL", "rows", 9)]
    stored = json.loads((target / "numbers_to_check.json").read_text(encoding="utf-8"))
    assert [n["found"] for n in stored[SAMPLE]] == ["PAGE", "NOT_FOUND"]


def test_import_never_overwrites_a_fixture_a_person_checked(
    analyses: Path, packs: Path, target: Path
) -> None:
    import_analyses(analyses, SourceFolder(packs), target)
    edit(target, lambda d: d.update(verified_by="A person", verified_on="2026-12-17"))
    before = (target / SAMPLE / "expected.json").read_bytes()
    with pytest.raises(ImportRefused, match=SAMPLE):
        import_analyses(analyses, SourceFolder(packs), target)
    assert (target / SAMPLE / "expected.json").read_bytes() == before


def test_import_refuses_an_empty_folder(
    tmp_path: Path, packs: Path, target: Path
) -> None:
    with pytest.raises(ImportRefused, match=r"analysis\.json"):
        import_analyses(tmp_path / "nowhere", SourceFolder(packs), target)


def test_import_command(
    analyses: Path, packs: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folders = ["--sources", str(packs), "--golden", str(target)]
    assert main(["import", "--analyses", str(analyses), *folders]) == 0
    assert SAMPLE in capsys.readouterr().out
    assert main(["import", "--analyses", str(target / "none"), *folders]) == 2
    assert "ERROR" in capsys.readouterr().err


def _report_args(tmp_path: Path, sources: Path) -> list[str]:
    return [
        "report",
        *("--golden", str(GOLDEN)),
        *("--recordings", str(tmp_path / "rec")),
        *("--sources", str(sources)),
    ]


def test_evaluate_without_source_packs_is_loud_and_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(_report_args(tmp_path, tmp_path / "nowhere")) == 1
    output = capsys.readouterr().out
    assert "CITATIONS NOT CHECKED" in output
    assert "GOLDEN_SOURCE_DIR" in output
    assert "NO ANSWER (21)" in output
    assert "Fixtures: 21" in output


def test_evaluate_reports_what_is_wrong_with_a_fixture(
    tmp_path: Path, packs: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(_report_args(tmp_path, packs)) == 1
    assert "FIXTURE PROBLEM T15" in capsys.readouterr().out


def test_evaluate_measures_recorded_answers(
    tmp_path: Path, by_tid: dict[str, Fixture], capsys: pytest.CaptureFixture[str]
) -> None:
    record(tmp_path / "rec", *(perfect_answer(f) for f in by_tid.values()))
    # Recall is perfect, but nobody has checked the fixtures: the command still says no.
    assert main(_report_args(tmp_path, tmp_path / "nowhere")) == 1
    output = capsys.readouterr().out
    assert "540/540" in output
    assert "A5: CANNOT PASS" in output


@pytest.mark.fr("FR-020")
def test_evaluate_live_refuses_a_tender_that_is_not_a_fixture(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The live source itself is tested in test_live.py; nothing is asked here."""
    args = [*_report_args(tmp_path, tmp_path), "--live", "--tenders", "T08,T99"]
    assert main(args) == 2
    assert "not a golden fixture: T99" in capsys.readouterr().err
