"""Rules that depend on other settings: credentials of enabled features, and the safety rules
for staging and production (blueprint §16, §18.3). Problems name variables, never values."""

from __future__ import annotations

from pathlib import Path

import pytest

from common.env import load_env_settings
from tests.settings.envfiles import deployed_values as _deployed
from tests.settings.envfiles import dev_values as _dev
from tests.settings.envfiles import problems_of as _problems

pytestmark = pytest.mark.fr("FR-001")


@pytest.mark.parametrize(
    ("mode", "secret"),
    [("subscription", "CLAUDE_CODE_OAUTH_TOKEN"), ("api_key", "ANTHROPIC_API_KEY")],
)
def test_llm_credential_required_unless_claude_is_off(mode: str, secret: str) -> None:
    values = _dev() | {"LLM_AUTH_MODE": mode, "LLM_PRODUCTION_MODE": "light"}
    assert f"{secret} or {secret}_FILE is required" in _problems(values)
    values["LLM_PRODUCTION_MODE"] = "off"
    assert load_env_settings(values).llm.production_mode == "off"


def test_enabled_channels_need_their_settings() -> None:
    values = _dev() | {"NOTIFY_CHANNELS": "telegram,email,whatsapp"}
    problems = _problems(values)
    for needed in (
        "TELEGRAM_BOT_TOKEN or TELEGRAM_BOT_TOKEN_FILE is required",
        "TELEGRAM_WEBHOOK_SECRET or TELEGRAM_WEBHOOK_SECRET_FILE is required",
        "TELEGRAM_OWNER_USER_ID is required",
        "SMTP_HOST is required",
        "SMTP_FROM is required",
        "WA_ACCESS_TOKEN or WA_ACCESS_TOKEN_FILE is required",
        "WA_PHONE_NUMBER_ID is required",
    ):
        assert needed in problems, problems


def test_enabled_channels_load_when_complete() -> None:
    values = _dev() | {
        "NOTIFY_CHANNELS": "telegram, email",
        "TELEGRAM_BOT_TOKEN": "123:telegram-test-token",
        "TELEGRAM_WEBHOOK_SECRET": "webhook-test-secret",
        "TELEGRAM_OWNER_USER_ID": "1000001",
        "TELEGRAM_FALLBACK_GROUP_ID": "-1001",
        "SMTP_HOST": "smtp.example.invalid",
        "SMTP_FROM": "tenders@example.invalid",
        "ALERT_EMAILS": "ops@example.invalid, admin@example.invalid",
    }
    notify = load_env_settings(values).notify
    assert notify.channels == ("telegram", "email")
    assert notify.telegram.owner_user_id == 1_000_001
    assert notify.telegram.fallback_group_id == -1001
    assert notify.email.port == 587
    assert notify.email.alert_emails == ("ops@example.invalid", "admin@example.invalid")


def test_github_settings_only_when_enabled() -> None:
    assert not load_env_settings(_dev()).github.enabled
    problems = _problems(_dev() | {"GITHUB_ENABLED": "true"})
    assert "GITHUB_APP_ID is required" in problems
    assert "GITHUB_APP_PRIVATE_KEY or GITHUB_APP_PRIVATE_KEY_FILE is required" in (
        problems
    )
    assert "GITHUB_INSTALLATION_ID is required" in problems


@pytest.mark.parametrize(
    ("key", "value", "expected"),
    [
        ("DATABASE_URL_FILE", None, "DATABASE_URL or DATABASE_URL_FILE is required"),
        ("TENDERSCOUT_SECRET_KEY_FILE", None, "TENDERSCOUT_SECRET_KEY or"),
        ("REDIS_URL_FILE", None, "REDIS_URL or REDIS_URL_FILE is required"),
        ("TENDERSCOUT_TLS_MODE", "off", "TENDERSCOUT_TLS_MODE must be service or"),
        ("TENDERSCOUT_ALLOWED_HOSTS", "*", "TENDERSCOUT_ALLOWED_HOSTS must not"),
        ("TENDERSCOUT_ALLOWED_HOSTS", None, "TENDERSCOUT_ALLOWED_HOSTS is required"),
        ("TENDERSCOUT_NUM_PROXIES", "0", "TENDERSCOUT_NUM_PROXIES must be at least 1"),
    ],
)
def test_deployed_environments_refuse_unsafe_settings(
    key: str, value: str | None, expected: str, tmp_path: Path
) -> None:
    values = _deployed("production", tmp_path)
    if value is None:
        values.pop(key, None)
    else:
        values[key] = value
    problems = _problems(values)
    assert any(expected in p for p in problems), problems


def test_deployed_environments_refuse_sqlite(tmp_path: Path) -> None:
    values = _deployed("staging", tmp_path)
    del values["DATABASE_URL_FILE"]
    values["DATABASE_URL"] = "sqlite:///build/dev.sqlite3"
    assert "DATABASE_URL must be PostgreSQL in staging and production" in (
        _problems(values)
    )


@pytest.mark.parametrize(
    "key",
    ["too-short", "s" * 64, "django-insecure-" + "a1b2c3d4e5" * 5],
    ids=["short", "few-distinct-characters", "django-insecure-prefix"],
)
def test_weak_secret_key_is_refused(key: str, tmp_path: Path) -> None:
    values = _deployed("production", tmp_path)
    weak = tmp_path / "weak"
    weak.write_text(key)
    weak.chmod(0o600)
    values["TENDERSCOUT_SECRET_KEY_FILE"] = str(weak)
    problems = _problems(values)
    assert any(
        p.startswith("TENDERSCOUT_SECRET_KEY must hold at least 50 characters")
        for p in problems
    )
    assert all(key not in p for p in problems)
