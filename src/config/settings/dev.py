"""
Module name   : config.settings.dev
Purpose       : Settings for a developer machine.
Description   : Fills any CITIZEN_API_* value that is not already set from
                config/environments/dev.env (values already in the environment win), then
                loads the shared defaults. Only dev may use the memory driver, the local JWKS
                file of tools/dev_idp.py, TLS_MODE=off on 127.0.0.1 and a random per-process
                secret key; common.env refuses all of these elsewhere. DEBUG stays False: an
                API needs no technical error pages (3D §4.12 B-11).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 CFG-01      Requirements : REQ-TBD
Unit tests    : src/common/tests/test_env.py (UT-055)
Hard-coding approval : none
Security notes: S3-ARC-12
Sample execute: .venv/bin/python src/manage.py runserver 127.0.0.1:8080

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

import os
from pathlib import Path

from common.env import read_env_file

_ENV_FILE = Path(__file__).resolve().parents[3] / "config" / "environments" / "dev.env"
for _key, _value in read_env_file(_ENV_FILE).items():
    os.environ.setdefault(_key, _value)

from config.settings.base import *  # noqa: E402, F403
