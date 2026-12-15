"""
Module name   : common.tests.test_env
Purpose       : Unit tests for the start-up settings check (UT-040..UT-055).
Description   : Every shipped environment file is loaded (with throwaway secret files for
                the shared ones) and must pass; each unsafe change must be refused with the
                key name and never the value (3D §4.6; S3-SEC-20, S3-SEC-26, S3-SEC-27).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 CFG-01      Requirements : REQ-TBD
Unit tests    : (this file)
Hard-coding approval : none
Sample execute: .venv/bin/pytest src/common/tests/test_env.py

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

from pathlib import Path

import pytest

from common.env import ConfigError, load_service_config, read_env_file

ENV_DIR = Path(__file__).resolve().parents[3] / "config" / "environments"


def _shared(name: str, tmp_path: Path) -> dict[str, str]:
    values = read_env_file(ENV_DIR / f"{name}.env")
    for key, content in {
        "SECRET_KEY": "k" * 30 + "Q7x!" * 10,
        "DB_PASSWORD": "db-password-for-test-only",
        "CACHE_PASSWORD": "cache-password-for-test-only",
    }.items():
        secret = tmp_path / key.lower()
        secret.write_text(content + "\n")
        values[f"CITIZEN_API_{key}_FILE"] = str(secret)
    return values


def _problems(values: dict[str, str]) -> list[str]:
    with pytest.raises(ConfigError) as caught:
        load_service_config(values)
    return caught.value.problems


@pytest.mark.parametrize("name", ["test", "uat", "prod"])
def test_ut040_shipped_shared_files_pass(name: str, tmp_path: Path) -> None:
    config = load_service_config(_shared(name, tmp_path))
    assert config.env == name
    assert config.shared
    assert config.data_driver == "sql"
    assert config.database.password == "db-password-for-test-only"


def test_ut041_shipped_dev_file_passes_with_a_random_key() -> None:
    first = load_service_config(read_env_file(ENV_DIR / "dev.env"))
    second = load_service_config(read_env_file(ENV_DIR / "dev.env"))
    assert first.data_driver == "memory"
    assert len(first.secret_key) >= 50
    assert first.secret_key != second.secret_key
    assert "secret_key" not in repr(first)


@pytest.mark.parametrize(
    ("key", "value", "expected"),
    [
        ("DATA_DRIVER", "memory", "DATA_DRIVER must be sql"),
        ("DB_SSL_MODE", "disable", "DB_SSL_MODE must be verify-full"),
        (
            "AUTH_JWKS_URL",
            "http://idp.example.go.ke/jwks",
            "AUTH_JWKS_URL must be https",
        ),
        ("AUTH_ISSUER", "http://idp.example.go.ke", "AUTH_ISSUER must be https"),
        ("TLS_MODE", "off", "TLS_MODE must be service or proxy"),
        ("CACHE_URL", "redis://cache:6379/0", "CACHE_URL must be rediss://"),
        ("ALLOWED_HOSTS", "*", "ALLOWED_HOSTS must not contain *"),
        (
            "PROBLEM_BASE_URL",
            "http://x.example.go.ke",
            "PROBLEM_BASE_URL must be https",
        ),
        ("NUM_PROXIES", "0", "NUM_PROXIES must be at least 1"),
        ("AUTH_ALGORITHMS", "HS256", "AUTH_ALGORITHMS allows only"),
        (
            "AUTH_MAX_TOKEN_AGE_MIN",
            "61",
            "AUTH_MAX_TOKEN_AGE_MIN must be an integer 1..60",
        ),
        (
            "RATE_LIMIT_USER_PER_MIN",
            "101",
            "RATE_LIMIT_USER_PER_MIN must be an integer",
        ),
        ("RATE_LIMIT_CLIENT_PER_MIN", "1001", "RATE_LIMIT_CLIENT_PER_MIN must be"),
        ("RATE_LIMIT_IP_PER_MIN", "x", "RATE_LIMIT_IP_PER_MIN must be"),
        ("PAGE_SIZE_MAX", "500", "PAGE_SIZE_MAX must be an integer 1..100"),
        ("ENV", "staging", "ENV must be one of"),
        ("LOG_LEVEL", "TRACE", "LOG_LEVEL must be one of"),
    ],
)
def test_ut042_unsafe_values_are_refused(
    key: str, value: str, expected: str, tmp_path: Path
) -> None:
    values = _shared("prod", tmp_path)
    values[f"CITIZEN_API_{key}"] = value
    problems = _problems(values)
    assert any(expected in p for p in problems), problems
    assert all(value not in p for p in problems if len(value) > 3)


def test_ut050_memory_driver_and_jwks_file_only_in_dev(tmp_path: Path) -> None:
    values = _shared("uat", tmp_path)
    values["CITIZEN_API_AUTH_JWKS_FILE"] = ".dev-idp/jwks.json"
    problems = _problems(values)
    assert any("exactly one" in p for p in problems)


def test_ut051_secret_values_in_variables_are_refused(tmp_path: Path) -> None:
    values = _shared("prod", tmp_path)
    values["CITIZEN_API_DB_PASSWORD"] = "inline-password-value"
    problems = _problems(values)
    assert any("must not hold a secret" in p for p in problems)
    assert all("inline-password-value" not in p for p in problems)


def test_ut052_missing_or_short_secret_files(tmp_path: Path) -> None:
    values = _shared("prod", tmp_path)
    values["CITIZEN_API_SECRET_KEY_FILE"] = str(tmp_path / "missing")
    assert any("cannot be read" in p for p in _problems(values))
    short = tmp_path / "short"
    short.write_text("too-short")
    values["CITIZEN_API_SECRET_KEY_FILE"] = str(short)
    assert any("at least 50" in p for p in _problems(values))
    empty = tmp_path / "empty"
    empty.write_text("\n")
    values["CITIZEN_API_SECRET_KEY_FILE"] = str(empty)
    assert any("is empty" in p for p in _problems(values))
    del values["CITIZEN_API_SECRET_KEY_FILE"]
    assert any("SECRET_KEY_FILE is required" in p for p in _problems(values))


def test_ut053_required_values_are_named(tmp_path: Path) -> None:
    values = _shared("prod", tmp_path)
    del values["CITIZEN_API_DB_HOST"]
    del values["CITIZEN_API_AUTH_ISSUER"]
    problems = _problems(values)
    assert "CITIZEN_API_DB_HOST is required" in problems
    assert "CITIZEN_API_AUTH_ISSUER is required" in problems


def test_ut054_env_file_parser(tmp_path: Path) -> None:
    good = tmp_path / "good.env"
    good.write_text('# comment\n\nA_B="quoted"\nC=plain value\n')
    assert read_env_file(good) == {"A_B": "quoted", "C": "plain value"}
    bad = tmp_path / "bad.env"
    bad.write_text("lower=case\n")
    with pytest.raises(ConfigError):
        read_env_file(bad)


def test_ut055_test_and_uat_files_never_name_production_hosts() -> None:
    prod = read_env_file(ENV_DIR / "prod.env")
    prod_hosts = {prod["CITIZEN_API_DB_HOST"], prod["CITIZEN_API_ALLOWED_HOSTS"]}
    for name in ("dev", "test", "uat"):
        text = (ENV_DIR / f"{name}.env").read_text()
        for host in prod_hosts:
            assert f"={host}\n" not in text
            assert f"//{host}" not in text
