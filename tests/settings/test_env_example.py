""".env.example documents every variable the loader reads, holds no secret value, and covers
blueprint Appendix B. A secret appears only as a commented <NAME>_FILE line."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest

from common.env import ConfigError, load_env_settings, read_env_file

pytestmark = pytest.mark.fr("FR-001")

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / ".env.example"
# Read by the settings modules rather than common/env.py.
SETTINGS_MODULE_KEYS = {"DJANGO_SETTINGS_MODULE", "TENDERSCOUT_CONFIG_DIR"}
# Read by gunicorn.conf.py on the servers.
GUNICORN_KEYS = {
    "TENDERSCOUT_BIND",
    "TENDERSCOUT_WORKERS",
    "TENDERSCOUT_TRUSTED_PROXY_IPS",
    "TENDERSCOUT_TLS_CERT_FILE",
    "TENDERSCOUT_TLS_KEY_FILE",
}
# Read as secrets (deployed URLs carry passwords) but the dev values hold none: the local
# PostgreSQL without a password, no Redis.
URLS_WITHOUT_CREDENTIALS_IN_DEV = {"DATABASE_URL", "REDIS_URL"}


class _Recording(dict[str, str]):
    def __init__(self, values: dict[str, str]) -> None:
        super().__init__(values)
        self.read: set[str] = set()

    def get(self, key: str, default: Any = None) -> Any:
        self.read.add(key)
        return super().get(key, default)


def _keys_read() -> set[str]:
    """Every variable the loader reads, with every optional feature switched on."""
    values = read_env_file(ROOT / "config" / "environments" / "dev.env") | {
        "NOTIFY_CHANNELS": "telegram,email,whatsapp",
        "GITHUB_ENABLED": "true",
        "LLM_PRODUCTION_MODE": "full",
    }
    recording = _Recording(values)
    try:
        load_env_settings(recording)
    except ConfigError:
        pass  # the feature settings are missing on purpose: only the names matter here
    return recording.read


def _documented() -> tuple[set[str], set[str]]:
    """(names set in the file, names shown only as commented examples)."""
    text = EXAMPLE.read_text(encoding="utf-8")
    active = set(re.findall(r"^([A-Z][A-Z0-9_]*)=", text, re.MULTILINE))
    commented = set(re.findall(r"^# ?([A-Z][A-Z0-9_]*)=", text, re.MULTILINE))
    return active, commented


def _with_secret_names() -> set[str]:
    """Documented names; a documented <NAME>_FILE also documents the secret <NAME>."""
    active, commented = _documented()
    names = active | commented
    return names | {n.removesuffix("_FILE") for n in names if n.endswith("_FILE")}


def test_every_variable_the_loader_reads_is_documented() -> None:
    documented = _with_secret_names()
    missing = {
        key
        for key in _keys_read()
        if key not in documented
        and not (key.endswith("_FILE") and key.removesuffix("_FILE") in documented)
    }
    assert not missing, sorted(missing)


def test_no_unknown_variable_is_documented() -> None:
    active, commented = _documented()
    read = _keys_read() | SETTINGS_MODULE_KEYS | GUNICORN_KEYS
    assert sorted((active | commented) - read) == []


def test_appendix_b_is_covered() -> None:
    blueprint = (ROOT / "docs" / "blueprint.md").read_text(encoding="utf-8")
    appendix = blueprint.split("### Appendix B", 1)[1].split("### Appendix C", 1)[0]
    names = set(re.findall(r"`([A-Z][A-Z0-9_]+)`", appendix))
    assert names, "Appendix B not found"
    assert sorted(names - _with_secret_names()) == []


def test_secrets_are_only_commented_file_paths() -> None:
    active, _ = _documented()
    text = EXAMPLE.read_text(encoding="utf-8")
    secret_names = {
        k.removesuffix("_FILE") for k in _keys_read() if k.endswith("_FILE")
    }
    assert secret_names
    for name in secret_names - URLS_WITHOUT_CREDENTIALS_IN_DEV:
        assert name not in active, f"{name} must not be set in .env.example"
        assert re.search(rf"^# ?{name}_FILE=", text, re.MULTILINE), name


def test_example_loads_as_dev_settings() -> None:
    values = read_env_file(EXAMPLE)
    assert load_env_settings(values).app_env == "dev"
