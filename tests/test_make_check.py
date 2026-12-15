"""`make check` runs ruff, the format check, mypy and pytest with coverage in one command
(README §3.1), and the FR marker and `--fr` option work (README §3.2)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import conftest

pytestmark = pytest.mark.fr("FR-001")

ROOT = Path(__file__).resolve().parents[1]


def _dry_run(target: str) -> str:
    make = shutil.which("make")
    assert make is not None, "make is not installed"
    result = subprocess.run(  # noqa: S603 - fixed program and arguments
        [make, "--no-print-directory", "-n", target],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    return result.stdout


def test_make_check_runs_ruff_mypy_and_pytest_from_one_command() -> None:
    commands = _dry_run("check")
    assert "ruff check ." in commands
    assert "ruff format --check ." in commands
    assert "mypy" in commands
    pytest_line = next(line for line in commands.splitlines() if "pytest" in line)
    assert "--cov=src" in pytest_line
    assert "--cov-fail-under=85" in pytest_line
    assert '-m "not live and not quality"' in pytest_line


def test_make_check_stops_at_the_first_failure() -> None:
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    assert "-ruff" not in makefile and "-$(BIN)" not in makefile  # no ignored errors


def test_make_check_creates_or_finds_the_python_3_14_venv() -> None:
    commands = _dry_run("check")
    assert ".venv" in commands
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    assert "3.14" in makefile
    assert "requirements-dev.txt" in makefile
    assert "--require-hashes" in makefile


@pytest.mark.parametrize(
    ("target", "marker"), [("quality", "quality"), ("live", "live")]
)
def test_quality_and_live_targets(target: str, marker: str) -> None:
    pytest_line = next(
        line for line in _dry_run(target).splitlines() if "pytest" in line
    )
    assert f"-m {marker}" in pytest_line


class _Item:
    def __init__(self, name: str, frs: list[str]) -> None:
        self.name = name
        self._marks = [SimpleNamespace(args=(fr,)) for fr in frs]

    def iter_markers(self, name: str) -> list[Any]:
        return self._marks if name == "fr" else []


def _config(fr: str | None) -> tuple[Any, list[Any]]:
    deselected: list[Any] = []
    hook = SimpleNamespace(pytest_deselected=lambda items: deselected.extend(items))
    return SimpleNamespace(getoption=lambda _name: fr, hook=hook), deselected


def test_fr_option_keeps_only_that_frs_tests() -> None:
    items: list[Any] = [_Item("a", ["FR-001"]), _Item("b", ["FR-020"]), _Item("c", [])]
    config, deselected = _config("FR-020")
    conftest.pytest_collection_modifyitems(config, items)
    assert [i.name for i in items] == ["b"]
    assert [i.name for i in deselected] == ["a", "c"]


def test_without_fr_option_everything_runs() -> None:
    items: list[Any] = [_Item("a", ["FR-001"]), _Item("c", [])]
    config, deselected = _config(None)
    conftest.pytest_collection_modifyitems(config, items)
    assert len(items) == 2
    assert deselected == []


def test_markers_are_registered(pytestconfig: pytest.Config) -> None:
    registered = "\n".join(pytestconfig.getini("markers"))
    for marker in ("fr(id)", "quality", "live"):
        assert marker in registered
