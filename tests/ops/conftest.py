"""Running tools/deploy.sh in a throwaway Git repository, with a fake compose that writes down what
it was asked (FR-049). No container is started."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GIT, BASH = (shutil.which(name) or name for name in ("git", "bash"))
FAKE_COMPOSE = """#!/bin/sh
echo "TAG=$TENDERSCOUT_IMAGE_TAG SECRETS=$TENDERSCOUT_SECRETS $*" >> "$COMPOSE_LOG"
"""
TOKEN = "claude_code_oauth_token"  # the one staging secret a person gives

type Deployed = tuple[subprocess.CompletedProcess[str], list[str]]


def git(repo: Path, *args: str) -> str:
    return subprocess.run(  # noqa: S603 - fixed program
        [GIT, "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    (repo / "tools").mkdir(parents=True)
    shutil.copy(ROOT / "tools/deploy.sh", repo / "tools/deploy.sh")
    (repo / "config/environments").mkdir(parents=True)
    for name in ("staging.env", "production.env"):
        shutil.copy(ROOT / "config/environments" / name, repo / "config/environments")
    (repo / ".gitignore").write_text("/build/\n")
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "one")
    return repo


def deploy(
    repo: Path,
    *args: str,
    compose: str = FAKE_COMPOSE,
    token: bool = True,
    env: dict[str, str] | None = None,
) -> Deployed:
    work = repo.parent
    program = work / "compose"
    program.write_text(compose)
    program.chmod(0o755)
    log = work / "compose.log"
    log.write_text("")
    secrets = work / "secrets"
    secrets.mkdir(mode=0o700, exist_ok=True)
    given = secrets / TOKEN
    if token and not given.exists():
        given.write_text("not-a-real-token\n")
        given.chmod(0o600)
    if not token:
        given.unlink(missing_ok=True)
    environ = {
        "PATH": os.environ["PATH"],
        "HOME": str(work),
        "TENDERSCOUT_COMPOSE": str(program),
        "COMPOSE_LOG": str(log),
        "STAGING_SECRETS_DIR": str(secrets),
        "DEPLOY_HEALTH_TRIES": "1",
        "DEPLOY_HEALTH_WAIT_S": "0",
    } | (env or {})
    done = subprocess.run(  # noqa: S603 - the script under test
        [BASH, str(repo / "tools/deploy.sh"), *args],
        cwd=repo,
        env=environ,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    return done, log.read_text().splitlines()
