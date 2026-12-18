"""Settings are validated when the process starts: a bad value stops Django before it serves.

These tests start a fresh interpreter (the way Gunicorn or manage.py would) with a clean
environment, so nothing from the test process leaks in.
"""

from __future__ import annotations

import base64
import os
import subprocess
import sys
from pathlib import Path

import pytest

from common.env import read_env_file

pytestmark = pytest.mark.fr("FR-001")

ROOT = Path(__file__).resolve().parents[2]
SETUP = "import django; django.setup(); print('started')"


def _start(env: dict[str, str], module: str) -> subprocess.CompletedProcess[str]:
    clean = {"PATH": os.environ.get("PATH", ""), "HOME": str(ROOT / "build")}
    return subprocess.run(  # noqa: S603 - fixed interpreter and arguments
        [sys.executable, "-c", SETUP],
        cwd=ROOT / "src",
        env=clean | env | {"DJANGO_SETTINGS_MODULE": module},
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def _production(tmp_path: Path) -> dict[str, str]:
    values = read_env_file(ROOT / "config" / "environments" / "production.env")
    secrets = {
        "TENDERSCOUT_SECRET_KEY_FILE": "startup-secret-key-for-tests-" * 3,
        "DATABASE_URL_FILE": "postgresql://ts:startup-db-pass@127.0.0.1:9/ts",
        "REDIS_URL_FILE": "redis://127.0.0.1:9/0",
        "ANTHROPIC_API_KEY_FILE": "startup-anthropic-key",
        "S3_ACCESS_KEY_FILE": "startup-s3-access-key",
        "S3_SECRET_KEY_FILE": "startup-s3-secret-key",
        "DATA_ENCRYPTION_KEY_FILE": base64.b64encode(os.urandom(32)).decode(),
    }
    for key, content in secrets.items():
        path = tmp_path / key.lower()
        path.write_text(content)
        path.chmod(0o600)
        values[key] = str(path)
    return values


def test_dev_settings_start() -> None:
    result = _start({}, "config.settings.dev")
    assert result.returncode == 0, result.stderr
    assert "started" in result.stdout


def test_production_settings_start_with_valid_values(tmp_path: Path) -> None:
    result = _start(_production(tmp_path), "config.settings.production")
    assert result.returncode == 0, result.stderr


def test_invalid_llm_auth_mode_stops_start_up(tmp_path: Path) -> None:
    env = _production(tmp_path) | {"LLM_AUTH_MODE": "foo"}
    result = _start(env, "config.settings.production")
    assert result.returncode != 0
    assert "LLM_AUTH_MODE must be one of subscription, api_key" in result.stderr


def test_bad_cron_stops_start_up(tmp_path: Path) -> None:
    env = _production(tmp_path) | {"MAIN_RUN_CRON": "0 25 * * *"}
    result = _start(env, "config.settings.production")
    assert result.returncode != 0
    assert "MAIN_RUN_CRON is not a valid cron" in result.stderr


def test_invalid_yaml_stops_start_up(tmp_path: Path) -> None:
    config = tmp_path / "config"
    config.mkdir()
    for name in ("keywords.yaml", "methods.yaml"):
        (config / name).write_text((ROOT / "config" / name).read_text())
    (config / "settings.yaml").write_text("auto_watch: [not, a, mapping]\n")
    result = _start({"TENDERSCOUT_CONFIG_DIR": str(config)}, "config.settings.dev")
    assert result.returncode != 0
    assert "settings.yaml" in result.stderr


def test_secret_values_never_reach_the_error(tmp_path: Path) -> None:
    env = _production(tmp_path) | {"TENDERSCOUT_ALLOWED_HOSTS": "*"}
    result = _start(env, "config.settings.production")
    assert result.returncode != 0
    assert "startup-db-pass" not in result.stderr
    assert "startup-anthropic-key" not in result.stderr


def test_production_settings_refuse_the_dev_environment() -> None:
    result = _start({}, "config.settings.production")
    assert result.returncode != 0


def test_deploy_check_passes_for_production(tmp_path: Path) -> None:
    clean = {"PATH": os.environ.get("PATH", ""), "HOME": str(ROOT / "build")}
    result = subprocess.run(  # noqa: S603 - fixed interpreter and arguments
        [sys.executable, "manage.py", "check", "--deploy", "--fail-level", "WARNING"],
        cwd=ROOT / "src",
        env=clean
        | _production(tmp_path)
        | {"DJANGO_SETTINGS_MODULE": "config.settings.production"},
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
