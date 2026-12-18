"""Settings for the automated tests (pytest-django).

Starts from config/environments/dev.env, never from a developer's .env, so every machine runs
the tests with the same values. The database is the local PostgreSQL 16 with pgvector
(tools/dev-db.sh, started by `make check`; ADR 0006): pytest-django creates its own test_
database there and drops it afterwards. TEST_DATABASE_URL points the tests elsewhere. Values
already in the environment win. The cache is local memory. Cookies keep the Secure flag.
"""

import base64
import os
from pathlib import Path

from common.env import read_env_file

_REPO = Path(__file__).resolve().parents[3]
_values = read_env_file(_REPO / "config" / "environments" / "dev.env")
_values["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://tenderscout@127.0.0.1:5442/tenderscout"
)
_values["REDIS_URL"] = ""
for _key, _value in _values.items():
    os.environ.setdefault(_key, _value)

# Private data is sealed with a key of this run only. A developer's own key is never used.
os.environ.pop("DATA_ENCRYPTION_KEY_FILE", None)
os.environ["DATA_ENCRYPTION_KEY"] = base64.b64encode(os.urandom(32)).decode()

from config.settings.base import *  # noqa: E402, F403

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher"
]  # speed; tests only

# The local Redis (tools/dev-redis.sh), in a database of its own: the tests empty it.
QUEUE_REDIS_URL = os.environ.get("TEST_REDIS_URL", "redis://127.0.0.1:6390/15")
CELERY_BROKER_URL = QUEUE_REDIS_URL

# No test opens a portal: the browser engine refuses any address but this machine's.
PORTALS_LOOPBACK_ONLY = True
