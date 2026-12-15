"""Storage settings (Appendix B): staging and production refuse to start without a bucket and
credentials, and the store is built from the loaded settings."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from django.conf import settings
from django.test import override_settings
from types_boto3_s3 import S3Client

from common.config_types import EnvSettings
from common.env import load_env_settings
from common.storage import ObjectStore, StorageConfigError, object_store_from_settings
from tests.settings.envfiles import deployed_values, problems_of
from tests.storage.conftest import storage_config

pytestmark = pytest.mark.fr("FR-003")


@pytest.mark.parametrize("name", ["staging", "production"])
def test_deployed_settings_need_bucket_and_credentials(
    name: str, tmp_path: Path
) -> None:
    values = deployed_values(name, tmp_path)
    assert load_env_settings(values).storage.bucket == "tenderscout"
    for key in ("S3_BUCKET", "S3_ACCESS_KEY_FILE", "S3_SECRET_KEY_FILE"):
        values.pop(key)
    problems = problems_of(values)
    assert "S3_BUCKET is required" in problems
    assert "S3_ACCESS_KEY or S3_ACCESS_KEY_FILE is required" in problems
    assert "S3_SECRET_KEY or S3_SECRET_KEY_FILE is required" in problems


def _env_with(storage_changes: dict[str, str]) -> EnvSettings:
    env: EnvSettings = settings.TENDERSCOUT_ENV
    return replace(env, storage=storage_config(**storage_changes))


def test_store_is_built_from_django_settings(s3: S3Client) -> None:
    with override_settings(TENDERSCOUT_ENV=_env_with({})):
        store = object_store_from_settings()
    assert isinstance(store, ObjectStore)
    store.check()


def test_store_from_settings_without_storage_fails_clearly() -> None:
    with (
        override_settings(TENDERSCOUT_ENV=_env_with({"bucket": "", "access_key": ""})),
        pytest.raises(StorageConfigError, match="S3_BUCKET.*S3_ACCESS_KEY"),
    ):
        object_store_from_settings()
