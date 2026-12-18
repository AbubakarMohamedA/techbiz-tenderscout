"""CI/CD (blueprint §18.2): every gate blocks, staging is deployed from `main`, production only after
a person approves it in the protected `production` environment."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

pytestmark = pytest.mark.fr("FR-049")

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/ci.yml"
BIN = ROOT / ".venv/bin"
MAKE = shutil.which("make") or "make"


@pytest.fixture(scope="module")
def workflow() -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load(WORKFLOW.read_text())
    return loaded


def _triggers(workflow: dict[Any, Any]) -> dict[str, Any]:
    on: dict[str, Any] = workflow["on"] if "on" in workflow else workflow[True]
    return on  # YAML 1.1 reads the key `on` as True


def _runs(job: dict[str, Any]) -> str:
    return "\n".join(step.get("run", "") for step in job["steps"])


def _gate(tool: str, args: list[str], cwd: Path) -> int:
    return subprocess.run(  # noqa: S603 - our own tools from .venv
        [str(BIN / tool), *args], cwd=cwd, capture_output=True, timeout=300, check=False
    ).returncode


def test_ci_fails_on_any_failing_test_ruff_or_mypy_error(
    workflow: dict[str, Any], tmp_path: Path
) -> None:
    on = _triggers(workflow)
    assert "pull_request" in on and on["push"]["branches"] == ["main"]
    checks = workflow["jobs"]["checks"]
    assert "make check" in _runs(checks).splitlines()
    # Nothing in CI is allowed to fail quietly.
    for name, job in workflow["jobs"].items():
        assert "continue-on-error" not in job, name
        for step in job.get("steps", []):
            assert "continue-on-error" not in step, (name, step)
            assert "|| true" not in step.get("run", ""), (name, step)
    # make check runs each gate as its own command, so the first failure stops it.
    make = subprocess.run(  # noqa: S603 - fixed program and arguments
        [MAKE, "--no-print-directory", "-n", "check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    ).stdout
    gates = [line for line in make.splitlines() if re.search(r"ruff|mypy|pytest", line)]
    assert len(gates) == 4
    assert not any("||" in line or line.startswith("-") for line in gates)
    # And each gate really fails on a broken file.
    (tmp_path / "lint.py").write_text("import os\n")
    (tmp_path / "types.py").write_text("x: int = 'not a number'\n")
    (tmp_path / "test_red.py").write_text("def test_red():\n    assert 1 == 2\n")
    assert (
        _gate("ruff", ["check", "--isolated", "--select", "F", "lint.py"], tmp_path)
        != 0
    )
    assert (
        _gate(
            "mypy",
            ["--no-incremental", "--config-file", "/dev/null", "types.py"],
            tmp_path,
        )
        != 0
    )
    assert _gate("pytest", ["-q", "-p", "no:cacheprovider", "--rootdir", ".", "-c", "/dev/null", "test_red.py"], tmp_path) != 0  # fmt: skip


def test_staging_deploy_from_main_production_needs_manual_approval(
    workflow: dict[str, Any],
) -> None:
    jobs = workflow["jobs"]
    gates = {"checks", "security", "images"}

    staging = jobs["deploy-staging"]
    assert "github.ref == 'refs/heads/main'" in staging["if"]
    assert "github.event_name == 'push'" in staging["if"]
    assert gates <= set(staging["needs"])
    assert "tools/deploy.sh staging" in _runs(staging)
    assert "tenderscout-staging" in staging["runs-on"]

    production = jobs["deploy-production"]
    assert "workflow_dispatch" in _triggers(workflow)
    assert production["if"] == "github.event_name == 'workflow_dispatch'"
    # The environment's required reviewers are the manual approval: the job waits for one of them.
    assert production["environment"]["name"] == "production"
    assert gates <= set(production["needs"])
    assert "tools/deploy.sh prod" in _runs(production)
    assert "tenderscout-production" in production["runs-on"]
    # The setup the owner does once on GitHub is written down.
    guide = (ROOT / "docs/deployment.md").read_text()
    assert "Required reviewers" in guide
    assert "tenderscout-staging" in guide


def test_ci_builds_the_three_images(workflow: dict[str, Any]) -> None:
    images = _runs(workflow["jobs"]["images"])
    for target in ("web", "crawl", "llm"):
        assert f"docker/Dockerfile.{target}" in images


def test_ci_keeps_the_secret_scan_sast_and_sca(workflow: dict[str, Any]) -> None:
    jobs = workflow["jobs"]
    assert "gitleaks" in _runs(jobs["checks"])
    security = _runs(jobs["security"])
    assert "semgrep scan" in security
    assert "tools/audit-deps.sh" in security
    assert "osv-scanner" in security
    assert jobs["release"]["environment"] == "production"


def test_every_action_is_pinned_to_a_commit(workflow: dict[str, Any]) -> None:
    for job in workflow["jobs"].values():
        for step in job.get("steps", []):
            if "uses" in step:
                assert re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", step["uses"]), step


def test_deploy_jobs_never_run_on_pull_requests(workflow: dict[str, Any]) -> None:
    for name in ("deploy-staging", "deploy-production"):
        assert "pull_request" not in workflow["jobs"][name]["if"]
        assert "github.event_name ==" in workflow["jobs"][name]["if"]
