"""The register stays out of Git, and no certificate can get in (§12.3, §16, go-live check A23)."""

from __future__ import annotations

import inspect
import re
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest
from django.apps import apps
from django.contrib import admin
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import models
from django.test import Client
from rest_framework.settings import api_settings

from common import storage_keys
from tenderscout import compliance
from tenderscout.db.models import ComplianceItem

pytestmark = pytest.mark.fr("FR-026")

ROOT = Path(__file__).resolve().parents[2]
STATUS_FILE = "compliance_status.yaml"
RULE = "compliance-status-file"


def _run(*command: str, cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed programs and arguments
        command, cwd=cwd, capture_output=True, text=True, check=False, timeout=60
    )


def test_the_status_file_is_git_ignored_in_every_folder() -> None:
    assert STATUS_FILE in (ROOT / ".gitignore").read_text().splitlines()
    for path in (STATUS_FILE, f"config/{STATUS_FILE}"):
        assert _run("git", "check-ignore", path).returncode == 0
    assert _run("git", "ls-files", f"*{STATUS_FILE}").stdout == ""


def test_the_ci_secret_scan_has_a_rule_for_the_status_file() -> None:
    config = tomllib.loads((ROOT / ".gitleaks.toml").read_text())
    [rule] = [r for r in config.get("rules", []) if r["id"] == RULE]
    for path in (STATUS_FILE, f"deploy/{STATUS_FILE}", "compliance_status.old.yml"):
        assert re.search(rule["path"], path)
    assert not re.search(rule["path"], "src/tenderscout/compliance/register.py")
    ci = (ROOT / ".github/workflows/ci.yml").read_text()
    assert "git --config .gitleaks.toml" in ci
    assert "--exit-code 1" in ci


@pytest.mark.skipif(shutil.which("gitleaks") is None, reason="gitleaks not installed")
def test_the_secret_scan_blocks_a_committed_status_file(tmp_path: Path) -> None:
    (tmp_path / STATUS_FILE).write_text("ISO_27001: false\n")
    who = ("-c", "user.name=test", "-c", "user.email=test@example.invalid")
    for command in (
        ("git", "init", "--quiet"),
        ("git", "add", "--force", "."),
        ("git", *who, "commit", "--quiet", "--no-verify", "-m", "a mistake"),
    ):
        assert _run(*command, cwd=tmp_path).returncode == 0
    config = str(ROOT / ".gitleaks.toml")
    scan = _run(
        *("gitleaks", "git", "--config", config, "--no-banner", "--redact"),
        *("--verbose", "--exit-code", "1", "."),
        cwd=tmp_path,
    )
    assert scan.returncode == 1
    assert RULE in scan.stdout


def test_make_check_refuses_a_tracked_status_file() -> None:
    guards = (ROOT / "tools/check-config-guards.sh").read_text()
    assert "git ls-files '*compliance_status*'" in guards


def test_no_file_upload_path_exists_for_certificates(client: Client) -> None:
    # The register has room for a status only.
    columns = {f.name for f in ComplianceItem._meta.concrete_fields}
    assert columns == {
        "key", "held", "number_value", "text_value", "issued_on", "valid_until",
        "updated_by", "updated_at",
    }  # fmt: skip
    # No table stores files.
    files = (models.FileField, models.BinaryField)
    for model in apps.get_app_config("tenderscout").get_models():
        assert not [f for f in model._meta.get_fields() if isinstance(f, files)]
    # The command takes text and a role, and its code never uses the object storage.
    assert list(inspect.signature(compliance.comply).parameters) == ["text", "actor"]
    folder = Path(inspect.getfile(compliance)).parent
    code = "".join(p.read_text() for p in folder.glob("*.py"))
    assert "storage" not in code
    # The storage layout has no place for them: a new kind of object must be added here.
    kinds = {
        name
        for name, function in inspect.getmembers(storage_keys, inspect.isfunction)
        if function.__module__ == storage_keys.__name__ and not name.startswith("_")
    }
    assert kinds == {
        "safe_part", "document", "notice", "portfolio", "pack", "portal_documents_zip",
        "tender_bundle_zip", "requirements_xlsx", "clarification_letter", "deadline_board_xlsx",
        "deadline_board_ics", "run_file", "ocds",
    }  # fmt: skip
    # The web side: the register is not in the admin, and the API reads JSON only.
    assert not admin.site.is_registered(ComplianceItem)
    assert [p.__name__ for p in api_settings.DEFAULT_PARSER_CLASSES] == ["JSONParser"]
    for path in ("/compliance/", "/upload/", "/health/live"):
        file = SimpleUploadedFile("certificate.pdf", b"%PDF-1.7 made up")
        assert client.post(path, {"file": file}).status_code in {404, 405}
