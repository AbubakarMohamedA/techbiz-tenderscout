"""
Module name   : config.settings.test
Purpose       : Settings for the automated tests (pytest-django), not for the shared test environment.
Description   : Starts from config/environments/dev.env (memory driver, local JWKS file),
                points the IdP key set at the throwaway file the tests write
                (tests/support), and uses a local-memory cache so every test starts with
                empty rate-limit counters. Values already in the environment win, which is how
                tools/test-int.sh switches to the SQL driver and a throwaway database
                (3D §5.3.6).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 CFG-01      Requirements : REQ-TBD
Unit tests    : (used by every test)
Hard-coding approval : none
Security notes: S3-ARC-12
Sample execute: DJANGO_SETTINGS_MODULE=config.settings.test pytest

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

import os
import tempfile
from pathlib import Path

from common.env import read_env_file

TEST_KEYS_DIR = Path(tempfile.gettempdir()) / f"citizen-api-test-keys-{os.getpid()}"
_ENV_FILE = Path(__file__).resolve().parents[3] / "config" / "environments" / "dev.env"
_values = read_env_file(_ENV_FILE)
_values["CITIZEN_API_AUTH_JWKS_FILE"] = str(TEST_KEYS_DIR / "jwks.json")
_values["CITIZEN_API_LOG_LEVEL"] = "INFO"
for _key, _value in _values.items():
    os.environ.setdefault(_key, _value)

from config.settings.base import *  # noqa: E402, F403
