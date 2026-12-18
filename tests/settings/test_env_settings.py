"""Environment settings (blueprint Appendix B, §18.3): loaded, typed and checked at start-up.

Every problem names the variable, never its value, so a secret cannot leak into an error.
"""

from __future__ import annotations

from datetime import date, time
from pathlib import Path

import pytest

from common.env import ConfigError, load_env_settings, read_env_file
from tests.settings.envfiles import ENV_DIR
from tests.settings.envfiles import deployed_values as _deployed
from tests.settings.envfiles import dev_values as _dev
from tests.settings.envfiles import problems_of as _problems

pytestmark = pytest.mark.fr("FR-001")

# Test: Settings load from env + YAML; missing required variable raises a clear error naming it


def test_dev_file_loads_into_typed_settings() -> None:
    settings = load_env_settings(_dev())
    assert settings.app_env == "dev"
    assert settings.tz == "Africa/Nairobi"
    assert settings.crawl.min_delay_s == 3.0
    assert settings.crawl.max_delay_s == 8.0
    assert settings.crawl.headless is True
    assert settings.llm.max_input_tokens == 60_000
    assert settings.llm.model_classify == "claude-haiku-5-5"
    assert settings.pipeline.main_run_cron == "0 0 * * *"
    assert settings.pipeline.deadline_board_cutoff == time(6, 30)
    assert settings.pipeline.training_start_date == date(2025, 7, 1)
    assert settings.pipeline.tender_categories == (
        "CONSULTANCY_SERVICES",
        "NON_CONSULTANCY_SERVICES",
        "GOODS",
    )
    assert settings.notify.email.max_mb == 20
    assert settings.embeddings.dim == 1024
    assert not settings.deployed


@pytest.mark.parametrize("name", ["staging", "production"])
def test_shipped_deployed_files_load(name: str, tmp_path: Path) -> None:
    settings = load_env_settings(_deployed(name, tmp_path))
    assert settings.app_env == name
    assert settings.deployed
    assert settings.database_url.startswith("postgresql://")
    assert settings.web.tls_mode != "off"


def test_dev_and_staging_files_never_name_production_hosts() -> None:
    production = read_env_file(ENV_DIR / "production.env")
    hosts = {h for h in production["TENDERSCOUT_ALLOWED_HOSTS"].split(",") if h}
    assert hosts
    for name in ("dev", "staging"):
        text = (ENV_DIR / f"{name}.env").read_text(encoding="utf-8")
        assert not any(host in text for host in hosts), name


@pytest.mark.parametrize("key", ["APP_ENV", "DATABASE_URL", "LLM_AUTH_MODE"])
def test_missing_required_variable_is_named(key: str) -> None:
    values = _dev()
    del values[key]
    problems = _problems(values)
    # Secrets such as DATABASE_URL may also come from a file: "X or X_FILE is required".
    assert any(p.startswith(f"{key} ") and p.endswith("is required") for p in problems)


def test_every_problem_is_reported_at_once() -> None:
    values = _dev()
    del values["APP_ENV"]
    values["LLM_AUTH_MODE"] = "foo"
    values["EMBEDDING_DIM"] = "lots"
    problems = _problems(values)
    assert len(problems) >= 3
    assert "Invalid settings" in str(ConfigError(problems))


def test_dev_secret_key_is_random_per_process_and_never_printed() -> None:
    first, second = load_env_settings(_dev()), load_env_settings(_dev())
    assert len(first.web.secret_key) >= 50
    assert first.web.secret_key != second.web.secret_key
    assert first.web.secret_key not in repr(first)


def test_secret_comes_from_a_file(tmp_path: Path) -> None:
    secret = tmp_path / "token"
    secret.write_text("oauth-from-file\n")
    secret.chmod(0o600)
    values = _dev() | {
        "LLM_PRODUCTION_MODE": "full",
        "CLAUDE_CODE_OAUTH_TOKEN_FILE": str(secret),
    }
    settings = load_env_settings(values)
    assert settings.llm.oauth_token == "oauth-from-file"
    assert "oauth-from-file" not in repr(settings)


def test_secret_in_both_variable_and_file_is_refused(tmp_path: Path) -> None:
    secret = tmp_path / "token"
    secret.write_text("x")
    values = _dev() | {
        "ANTHROPIC_API_KEY": "inline-key-value",
        "ANTHROPIC_API_KEY_FILE": str(secret),
    }
    problems = _problems(values)
    assert "ANTHROPIC_API_KEY and ANTHROPIC_API_KEY_FILE are both set: use one" in (
        problems
    )
    assert all("inline-key-value" not in p for p in problems)


def test_unreadable_or_empty_secret_file(tmp_path: Path) -> None:
    values = _dev() | {"SMTP_PASSWORD_FILE": str(tmp_path / "missing")}
    assert "SMTP_PASSWORD_FILE cannot be read" in _problems(values)
    empty = tmp_path / "empty"
    empty.write_text("\n")
    empty.chmod(0o600)
    values["SMTP_PASSWORD_FILE"] = str(empty)
    assert "SMTP_PASSWORD_FILE is empty" in _problems(values)


def test_env_file_parser(tmp_path: Path) -> None:
    good = tmp_path / "good.env"
    good.write_text('# comment\n\nA_B="quoted"\nC=plain value\nD=\n')
    assert read_env_file(good) == {"A_B": "quoted", "C": "plain value", "D": ""}
    bad = tmp_path / "bad.env"
    bad.write_text("lower=case\n")
    with pytest.raises(ConfigError):
        read_env_file(bad)


# Test: Invalid values (e.g. LLM_AUTH_MODE=foo, bad cron) are rejected at start-up


@pytest.mark.parametrize(
    ("key", "value", "expected"),
    [
        ("LLM_AUTH_MODE", "foo", "LLM_AUTH_MODE must be one of subscription, api_key"),
        ("MAIN_RUN_CRON", "61 0 * * *", "MAIN_RUN_CRON is not a valid cron"),
        ("MAIN_RUN_CRON", "every night", "MAIN_RUN_CRON is not a valid cron"),
        ("MAIN_RUN_CRON", "0 0 * *", "MAIN_RUN_CRON is not a valid cron"),
        ("MAIN_RUN_CRON", "0 24 * * *", "MAIN_RUN_CRON is not a valid cron"),
        ("MAIN_RUN_CRON", "*/0 * * * *", "MAIN_RUN_CRON is not a valid cron"),
        ("MAIN_RUN_CRON", "0 5-2 * * *", "MAIN_RUN_CRON is not a valid cron"),
        ("APP_ENV", "live", "APP_ENV must be one of dev, staging, production"),
        ("LLM_PRODUCTION_MODE", "medium", "LLM_PRODUCTION_MODE must be one of"),
        ("HEADLESS", "maybe", "HEADLESS must be true or false"),
        ("CRAWL_MIN_DELAY_S", "1", "CRAWL_MIN_DELAY_S must be a number 3"),
        ("CRAWL_MAX_DELAY_S", "x", "CRAWL_MAX_DELAY_S must be a number"),
        ("TZ", "Mars/Olympus_Mons", "TZ is not a known time zone"),
        ("DEADLINE_BOARD_CUTOFF", "25:00", "DEADLINE_BOARD_CUTOFF must be a time"),
        ("TRAINING_START_DATE", "2025-13-01", "TRAINING_START_DATE must be a date"),
        ("NOTIFY_CHANNELS", "sms", "NOTIFY_CHANNELS may only list"),
        ("TENDER_CATEGORIES", "FOOD", "TENDER_CATEGORIES may only list"),
        ("EMBEDDING_DIM", "-1", "EMBEDDING_DIM must be an integer"),
        ("LLM_MAX_INPUT_TOKENS", "0", "LLM_MAX_INPUT_TOKENS must be an integer"),
        ("FIRST_NIGHT_EMAIL_MIN_SCORE", "101", "FIRST_NIGHT_EMAIL_MIN_SCORE must be"),
        ("FIRST_NIGHT_MODE", "yes", "FIRST_NIGHT_MODE must be true or false"),
        ("TELEGRAM_OWNER_USER_ID", "abc", "TELEGRAM_OWNER_USER_ID must be an integer"),
        ("LLM_DAILY_BUDGET_USD", "-5", "LLM_DAILY_BUDGET_USD must be a number"),
        ("ALERT_EMAILS", "not-an-address", "ALERT_EMAILS must list e-mail addresses"),
        ("DATABASE_URL", "mysql://db/x", "DATABASE_URL must be postgresql://"),
        ("REDIS_URL", "http://cache", "REDIS_URL must be redis:// or rediss://"),
        ("TENDERSCOUT_LOG_LEVEL", "TRACE", "TENDERSCOUT_LOG_LEVEL must be one of"),
        ("TENDERSCOUT_TLS_MODE", "maybe", "TENDERSCOUT_TLS_MODE must be one of"),
    ],
)
def test_invalid_values_are_rejected(key: str, value: str, expected: str) -> None:
    values = _dev() | {key: value}
    problems = _problems(values)
    assert any(expected in p for p in problems), problems
    assert all(value not in p for p in problems if len(value) > 3)


@pytest.mark.parametrize(
    "cron",
    ["0 0 * * *", "30 23 * * *", "0 2,4 * * *", "*/15 0-6 * * 1-5", "0 8 * * 7"],
)
def test_valid_cron_expressions_are_accepted(cron: str) -> None:
    assert load_env_settings(_dev() | {"MAIN_RUN_CRON": cron}).pipeline.main_run_cron


def test_crawl_maximum_below_minimum_is_refused() -> None:
    values = _dev() | {"CRAWL_MIN_DELAY_S": "6", "CRAWL_MAX_DELAY_S": "4"}
    assert "CRAWL_MAX_DELAY_S must not be below CRAWL_MIN_DELAY_S" in (
        _problems(values)
    )
