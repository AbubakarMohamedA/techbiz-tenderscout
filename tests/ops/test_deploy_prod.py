"""tools/deploy.sh on production: only inside the GitHub job `deploy-production`, which waits for a
required reviewer of the `production` environment (manual approval, blueprint §18.2)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.ops.conftest import ROOT, TOKEN, deploy, git

pytestmark = pytest.mark.fr("FR-049")

APPROVED_JOB = {"GITHUB_ACTIONS": "true", "GITHUB_JOB": "deploy-production"}
STACK_SECRETS = ("postgres_password", "s3.json", "s3_sse_kek", "grafana_admin_password")


def _mounted(repo: Path, *, complete: bool = True) -> Path:
    """What the server's secret manager writes."""
    mounted = repo.parent / "mounted-secrets"
    mounted.mkdir()
    env = (ROOT / "config/environments/production.env").read_text()
    names = re.findall(r"^[A-Z0-9_]+_FILE=/run/secrets/tenderscout/(\S+)$", env, re.M)
    for name in [*names, *STACK_SECRETS] if complete else []:
        (mounted / name).write_text("x")
    return mounted


def test_production_runs_only_in_the_approved_github_job(repo: Path) -> None:
    done, calls = deploy(repo, "prod")
    assert done.returncode != 0
    assert "approved GitHub job" in done.stderr
    assert calls == []

    mounted = _mounted(repo)
    done, calls = deploy(
        repo, "prod", env=APPROVED_JOB | {"TENDERSCOUT_SECRETS": str(mounted)}
    )
    assert done.returncode == 0, done.stderr
    assert calls and all("-f docker/compose.prod.yml" in call for call in calls)
    assert not any("--create" in call for call in calls)  # its bucket is made by hand
    assert all(f"SECRETS={mounted} " in call for call in calls)


def test_production_never_makes_secrets(repo: Path) -> None:
    done, calls = deploy(repo, "prod", env=APPROVED_JOB)
    assert done.returncode != 0
    assert "TENDERSCOUT_SECRETS" in done.stderr
    assert calls == []
    assert [p.name for p in (repo.parent / "secrets").iterdir()] == [TOKEN]


def test_production_names_missing_secret_files(repo: Path) -> None:
    mounted = _mounted(repo, complete=False)
    done, calls = deploy(
        repo, "prod", env=APPROVED_JOB | {"TENDERSCOUT_SECRETS": str(mounted)}
    )
    assert done.returncode != 0
    assert "database_url" in done.stderr
    assert calls == []


def test_production_refuses_a_branch_other_than_main_or_a_tag(repo: Path) -> None:
    git(repo, "checkout", "-q", "-b", "feature")
    done, calls = deploy(repo, "prod", env=APPROVED_JOB)
    assert done.returncode != 0
    assert "main or a version tag" in done.stderr
    assert calls == []


def test_production_runs_a_version_tag(repo: Path) -> None:
    git(repo, "checkout", "-q", "-b", "release")
    git(repo, "tag", "v1.0.0")
    mounted = _mounted(repo)
    done, _ = deploy(
        repo, "prod", env=APPROVED_JOB | {"TENDERSCOUT_SECRETS": str(mounted)}
    )
    assert done.returncode == 0, done.stderr
