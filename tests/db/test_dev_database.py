"""`make check` starts the local PostgreSQL (tools/dev-db.sh), and when no database answers
the tests stop with one clear command instead of skipping (README §3, ADR 0006)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

import conftest

pytestmark = pytest.mark.fr("FR-002")

ROOT = Path(__file__).resolve().parents[2]


def test_make_check_starts_the_database_before_pytest() -> None:
    make = shutil.which("make")
    assert make is not None
    commands = subprocess.run(  # noqa: S603 - fixed program and arguments
        [make, "--no-print-directory", "-n", "check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    ).stdout.splitlines()
    start = next(i for i, c in enumerate(commands) if "tools/dev-db.sh start" in c)
    tests = next(i for i, c in enumerate(commands) if "pytest" in c)
    assert start < tests


def test_dev_db_script_uses_the_agreed_container() -> None:
    script = (ROOT / "tools" / "dev-db.sh").read_text(encoding="utf-8")
    assert "NAME=tenderscout-pg" in script
    assert "IMAGE=docker.io/pgvector/pgvector:pg16" in script
    assert '-p "$HOST:$PORT:5432"' in script
    assert "HOST=127.0.0.1" in script
    assert "PORT=${TENDERSCOUT_DEV_DB_PORT:-5442}" in script


def test_compose_file_matches_the_script() -> None:
    compose = yaml.safe_load((ROOT / "docker" / "compose.dev.yml").read_text("utf-8"))
    service = compose["services"]["postgres"]
    assert service["image"] == "docker.io/pgvector/pgvector:pg16"
    assert service["container_name"] == "tenderscout-pg"
    assert service["ports"] == ["127.0.0.1:5442:5432"]


def test_an_unreachable_database_gives_one_clear_command() -> None:
    db = {"HOST": "127.0.0.1", "PORT": 1, "NAME": "tenderscout"}
    message = conftest.database_unreachable_message(db)
    assert message is not None
    assert "127.0.0.1:1" in message
    assert "tools/dev-db.sh start" in message


def test_a_reachable_database_gives_no_message() -> None:
    from django.conf import settings

    assert conftest.database_unreachable_message(settings.DATABASES["default"]) is None


def test_tests_never_skip_silently(pytestconfig: pytest.Config) -> None:
    # -ra lists every skip in the summary; and the database check exits rather than skips.
    assert "-ra" in pytestconfig.getini("addopts")
    source = (ROOT / "conftest.py").read_text(encoding="utf-8")
    assert "pytest.skip" not in source
    assert "pytest.exit" in source
