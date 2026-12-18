"""tools/deploy.sh on staging: this laptop runs the checked-out `main` (owner's decision, 17 Dec
2026), and `make staging-up` / `make staging-down` start and stop it."""

from __future__ import annotations

import shutil
import stat
import subprocess
from pathlib import Path

import pytest

from tests.ops.conftest import FAKE_COMPOSE, ROOT, TOKEN, deploy, git

pytestmark = pytest.mark.fr("FR-049")

MAKE = shutil.which("make") or "make"


def test_staging_deploys_the_checked_out_main(repo: Path) -> None:
    done, calls = deploy(repo, "staging")
    assert done.returncode == 0, done.stderr
    sha = git(repo, "rev-parse", "--short=12", "HEAD")
    assert calls and all(f"TAG={sha} " in call for call in calls)
    steps = [call.split(" ", 2)[2] for call in calls]
    files = "-p tenderscout-staging -f docker/compose.stack.yml -f docker/compose.staging.yml"
    assert all(step.startswith(files) for step in steps)
    order = [s.removeprefix(files + " ") for s in steps]
    migrate = "run --rm api python src/manage.py migrate --noinput"
    # The web image first: the crawl and Claude images are built on it.
    assert [o for o in order if not o.startswith("exec ")] == [
        "build api",
        "build worker-crawl worker-llm parser",
        "up -d postgres redis s3",
        migrate,
        "run --rm api python src/manage.py storage_setup --create",
        "up -d",
    ]
    ready = "exec -T postgres pg_isready -U tenderscout -d tenderscout"
    assert order.index(ready) < order.index(migrate)
    after_up = order[order.index("up -d") :]
    assert any(o.startswith("exec -T api python") for o in after_up)
    assert f"staging {sha} is up" in done.stdout


def test_staging_refuses_another_branch(repo: Path) -> None:
    git(repo, "checkout", "-q", "-b", "feature")
    done, calls = deploy(repo, "staging")
    assert done.returncode != 0
    assert "staging runs main only" in done.stderr
    assert calls == []


def test_staging_refuses_uncommitted_changes(repo: Path) -> None:
    (repo / "tools/new.txt").write_text("x")
    done, calls = deploy(repo, "staging")
    assert done.returncode != 0
    assert "uncommitted changes" in done.stderr
    assert calls == []


def test_staging_makes_its_own_secrets_once_and_closed(repo: Path) -> None:
    done, calls = deploy(repo, "staging")
    assert done.returncode == 0, done.stderr
    secrets = repo.parent / "secrets"
    assert stat.S_IMODE(secrets.stat().st_mode) == 0o700
    made = {p.name: p.read_text() for p in secrets.iterdir()}
    assert made.pop(TOKEN) == "not-a-real-token\n"  # given, never made
    for name in (
        "secret_key", "data_encryption_key", "postgres_password", "database_url",
        "redis_url", "s3_access_key", "s3_secret_key", "s3_sse_kek", "s3.json",
        "grafana_admin_password",
    ):  # fmt: skip
        assert made[name].strip(), name
        assert stat.S_IMODE((secrets / name).stat().st_mode) == 0o600
    assert made["postgres_password"].strip() in made["database_url"]
    assert made["s3_secret_key"].strip() in made["s3.json"]
    assert all(f"SECRETS={secrets} " in call for call in calls)
    # Nothing secret is printed.
    for value in made.values():
        assert value.strip() not in done.stdout + done.stderr
    # A second deploy keeps them: the database and the sealed rows depend on them.
    again, _ = deploy(repo, "staging")
    assert again.returncode == 0
    kept = {p.name: p.read_text() for p in secrets.iterdir() if p.name != TOKEN}
    assert kept == made


def test_staging_names_a_missing_given_secret(repo: Path) -> None:
    done, calls = deploy(repo, "staging", token=False)
    assert done.returncode != 0
    assert TOKEN in done.stderr
    assert calls == []  # nothing is started without it


def test_staging_down_stops_and_keeps_the_data(repo: Path) -> None:
    git(repo, "checkout", "-q", "-b", "feature")  # stopping works from any branch
    done, calls = deploy(repo, "staging", "down")
    assert done.returncode == 0, done.stderr
    assert len(calls) == 1 and calls[0].endswith(" down")
    assert "-v" not in calls[0].split()


def test_unknown_arguments_are_refused(repo: Path) -> None:
    for args in (("qa",), ("staging", "explode"), ()):
        done, calls = deploy(repo, *args)
        assert done.returncode == 2
        assert "usage" in done.stderr
        assert calls == []


def test_a_trial_can_leave_out_the_scheduler_and_the_crawler(repo: Path) -> None:
    """So that a trial run never reads the portals (no Beat, no crawl worker)."""
    only = "api worker-default caddy"
    done, calls = deploy(repo, "staging", env={"DEPLOY_ONLY": only})
    assert done.returncode == 0, done.stderr
    ups = [call.split(" up -d", 1)[1] for call in calls if " up -d" in call]
    assert ups == [" postgres redis s3", f" {only}"]


def test_a_stack_that_never_gets_healthy_fails_the_deploy(repo: Path) -> None:
    unhealthy = FAKE_COMPOSE + 'case "$*" in *exec*) exit 1;; esac\n'
    done, _ = deploy(
        repo, "staging", compose=unhealthy, env={"DEPLOY_HEALTH_TRIES": "2"}
    )
    assert done.returncode != 0
    assert "not healthy" in done.stderr


def test_the_make_targets_can_run_the_script() -> None:
    assert (ROOT / "tools/deploy.sh").stat().st_mode & stat.S_IXUSR


def test_make_targets_start_and_stop_staging() -> None:
    for target, command in (
        ("staging-up", "tools/deploy.sh staging up"),
        ("staging-down", "tools/deploy.sh staging down"),
    ):
        dry = subprocess.run(  # noqa: S603 - fixed program and arguments
            [MAKE, "--no-print-directory", "-n", target],
            cwd=ROOT, capture_output=True, text=True, check=True, timeout=30,
        ).stdout  # fmt: skip
        assert command in dry
