"""Nothing private is in Git: no secrets, no compliance status, no certificates or CVs (§12.3, §16,
go-live check A23). CI runs the same gitleaks configuration over the whole history."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from tenderscout.compliance.items import ITEMS

pytestmark = pytest.mark.fr("FR-048")

ROOT = Path(__file__).resolve().parents[2]
GUARDS = "tools/check-config-guards.sh"
needs_gitleaks = pytest.mark.skipif(
    shutil.which("gitleaks") is None, reason="gitleaks not installed (CI runs it)"
)


def _run(*command: str, cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed programs and arguments
        command, cwd=cwd, capture_output=True, text=True, check=False, timeout=300
    )


def _scan(folder: Path) -> subprocess.CompletedProcess[str]:
    config = str(ROOT / ".gitleaks.toml")
    return _run(
        *("gitleaks", "git", "--config", config, "--no-banner", "--redact"),
        *("--verbose", "--exit-code", "1", "."),
        cwd=folder,
    )


@needs_gitleaks
def test_repository_scan_finds_no_compliance_status_or_secrets() -> None:
    scan = _scan(ROOT)
    assert scan.returncode == 0, scan.stdout


def _repository_with(folder: Path, name: str, text: str) -> Path:
    """A repository with what the guards read, and one more file."""
    for part in ("config", "tools", ".gitignore", ".env.example"):
        source = ROOT / part
        if source.is_dir():
            shutil.copytree(source, folder / part)
        else:
            shutil.copyfile(source, folder / part)
    (folder / "src/config").mkdir(parents=True)
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    who = ("-c", "user.name=test", "-c", "user.email=test@example.invalid")
    for command in (
        ("git", "init", "--quiet"),
        ("git", "add", "--force", "."),
        ("git", *who, "commit", "--quiet", "--no-verify", "-m", "a mistake"),
    ):
        assert _run(*command, cwd=folder).returncode == 0
    return folder


# The seed file under another name, and a copy of what `compliance_register show` prints.
STATUS = [
    ("config/our-items.yaml", "TAX_COMPLIANCE: true 30/06/2027\nISO_27001: false\n"),
    ("notes.txt", "x\n✅ ISO_27001: held, valid until 30/06/2027\n"),
]


@pytest.mark.parametrize(("name", "text"), STATUS)
def test_a_status_list_under_any_name_is_refused(
    tmp_path: Path, name: str, text: str
) -> None:
    guards = _run("bash", GUARDS, cwd=_repository_with(tmp_path, name, text))
    assert guards.returncode == 1
    assert f"{name} holds our compliance status" in guards.stdout
    assert "30/06/2027" not in guards.stdout  # it names the file, not what is in it


@needs_gitleaks
@pytest.mark.parametrize(("name", "text"), STATUS)
def test_the_secret_scan_of_ci_refuses_it_too(
    tmp_path: Path, name: str, text: str
) -> None:
    scan = _scan(_repository_with(tmp_path, name, text))
    assert scan.returncode == 1
    assert "compliance-status-list" in scan.stdout


@pytest.mark.parametrize(
    "name", ["certificate.pdf", "docs/cv.docx", "Method_Checklists.xlsx", "src/id.JPG"]
)
def test_certificates_cvs_and_exports_are_refused(tmp_path: Path, name: str) -> None:
    guards = _run("bash", GUARDS, cwd=_repository_with(tmp_path, name, "made up"))
    assert guards.returncode == 1
    assert f"{name} is a document" in guards.stdout


def test_the_guards_pass_on_this_repository() -> None:
    guards = _run("bash", GUARDS)
    assert guards.returncode == 0, guards.stdout


def test_the_guards_know_every_item_of_the_register() -> None:
    for text in ((ROOT / GUARDS).read_text(), (ROOT / ".gitleaks.toml").read_text()):
        assert [key for key in ITEMS if key not in text] == []
