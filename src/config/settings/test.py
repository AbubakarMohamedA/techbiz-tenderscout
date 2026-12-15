"""Settings for the automated tests (pytest-django).

Starts from config/environments/dev.env, never from a developer's .env, so every machine runs
the tests with the same values; uses an in-memory SQLite database and the local-memory cache.
Values already in the environment win. Cookies keep the Secure flag, as on the servers.
"""

import os
from pathlib import Path

from common.env import read_env_file

_REPO = Path(__file__).resolve().parents[3]
_values = read_env_file(_REPO / "config" / "environments" / "dev.env")
_values["DATABASE_URL"] = "sqlite:///:memory:"
_values["REDIS_URL"] = ""
for _key, _value in _values.items():
    os.environ.setdefault(_key, _value)

from config.settings.base import *  # noqa: E402, F403

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher"
]  # speed; tests only
