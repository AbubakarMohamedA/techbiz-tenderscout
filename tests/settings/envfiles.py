"""Shared helpers for the settings tests: the shipped env files, with throwaway secret files."""

from __future__ import annotations

from pathlib import Path

import pytest

from common.env import ConfigError, load_env_settings, read_env_file

ENV_DIR = Path(__file__).resolve().parents[2] / "config" / "environments"
SECRET_FILES = {
    "TENDERSCOUT_SECRET_KEY": "k" * 40 + "Q7x!" * 5,
    "DATABASE_URL": "postgresql://tenderscout:db-pass-for-tests@db:5432/tenderscout",
    "REDIS_URL": "redis://redis:6379/0",
    "ANTHROPIC_API_KEY": "anthropic-key-for-tests",
    "CLAUDE_CODE_OAUTH_TOKEN": "oauth-token-for-tests",
    "S3_ACCESS_KEY": "s3-access-key-for-tests",
    "S3_SECRET_KEY": "s3-secret-key-for-tests",
}


def dev_values() -> dict[str, str]:
    return read_env_file(ENV_DIR / "dev.env")


def deployed_values(name: str, tmp_path: Path) -> dict[str, str]:
    """A shipped staging/production file with throwaway secret files."""
    values = read_env_file(ENV_DIR / f"{name}.env")
    for key, content in SECRET_FILES.items():
        if f"{key}_FILE" in values:
            secret = tmp_path / key.lower()
            secret.write_text(content + "\n")
            values[f"{key}_FILE"] = str(secret)
    return values


def problems_of(values: dict[str, str]) -> list[str]:
    with pytest.raises(ConfigError) as caught:
        load_env_settings(values)
    return caught.value.problems
