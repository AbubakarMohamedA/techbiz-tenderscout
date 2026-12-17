"""Settings for a developer machine.

Fills any value not already in the environment from the git-ignored .env (if there is one),
then from config/environments/dev.env, then loads the shared defaults. Cookies may travel over
plain HTTP on 127.0.0.1 here only; DEBUG stays False.
"""

import os
from pathlib import Path

from common.env import read_env_file

_REPO = Path(__file__).resolve().parents[3]
for _file in (_REPO / ".env", _REPO / "config" / "environments" / "dev.env"):
    if _file.is_file():
        for _key, _value in read_env_file(_file).items():
            os.environ.setdefault(_key, _value)

from common.error_tracking import start as start_error_tracking  # noqa: E402
from config.settings.base import *  # noqa: E402, F403
from config.settings.base import TENDERSCOUT_ENV  # noqa: E402

if TENDERSCOUT_ENV.app_env != "dev":
    from django.core.exceptions import ImproperlyConfigured

    raise ImproperlyConfigured("config.settings.dev needs APP_ENV=dev")

start_error_tracking(TENDERSCOUT_ENV)  # off without SENTRY_DSN

SESSION_COOKIE_SECURE = False  # runserver on http://127.0.0.1 only
CSRF_COOKIE_SECURE = False
