"""Secrets come from files that only their owner can read; the source can be exchanged (§16)."""

from __future__ import annotations

import base64
import os
from pathlib import Path

import pytest

from common.env import load_env_settings
from common.env_reader import EnvReader
from common.secret_files import SecretUnreadable
from tests.settings.envfiles import deployed_values, dev_values, problems_of

pytestmark = pytest.mark.fr("FR-048")


def test_a_secret_file_that_others_can_read_is_refused(tmp_path: Path) -> None:
    secret = tmp_path / "sentry"
    secret.write_text("made-up-value")
    secret.chmod(0o640)
    values = dev_values() | {"SENTRY_DSN_FILE": str(secret)}
    [problem] = problems_of(values)
    assert problem == "SENTRY_DSN_FILE can be read by other users: chmod 600"
    secret.chmod(0o600)
    assert load_env_settings(values).services.sentry_dsn == "made-up-value"


def test_another_secret_manager_can_be_plugged_in() -> None:
    def vault(path: str) -> str:
        if path != "kv/tenderscout/sentry":
            raise SecretUnreadable("is not in the vault")
        return "from-the-vault\n"

    values = {"SENTRY_DSN_FILE": "kv/tenderscout/sentry", "S3_SECRET_KEY_FILE": "kv/x"}
    reader = EnvReader(values, read_secret=vault)
    assert reader.secret("SENTRY_DSN") == "from-the-vault"
    assert reader.secret("S3_SECRET_KEY") == ""
    assert reader.problems == ["S3_SECRET_KEY_FILE is not in the vault"]


@pytest.mark.parametrize("name", ["staging", "production"])
def test_the_servers_need_the_encryption_key_and_the_parser(
    name: str, tmp_path: Path
) -> None:
    values = deployed_values(name, tmp_path)
    assert load_env_settings(values).safety.parser_socket
    del values["DATA_ENCRYPTION_KEY_FILE"]
    del values["TENDERSCOUT_PARSER_SOCKET"]
    assert problems_of(values) == [
        "DATA_ENCRYPTION_KEY or DATA_ENCRYPTION_KEY_FILE is required",
        "TENDERSCOUT_PARSER_SOCKET is required",
    ]


def test_a_wrong_key_stops_the_start_without_showing_it() -> None:
    good = base64.b64encode(os.urandom(32)).decode()
    values = dev_values() | {"DATA_ENCRYPTION_KEY": good}
    assert load_env_settings(values).services.data_encryption_key == good
    [problem] = problems_of(dev_values() | {"DATA_ENCRYPTION_KEY": good[:20]})
    assert problem.startswith("DATA_ENCRYPTION_KEY must be 32 random bytes")
    assert good[:20] not in problem
