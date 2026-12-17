"""Settings for the servers: staging and production.

The same settings module runs on both; only the environment values differ
(config/environments/*.env plus mounted secret files). Refuses APP_ENV=dev. Adds HSTS (one
year, subdomains, preload), the HTTPS redirect, and SECURE_PROXY_SSL_HEADER only when TLS ends at a
trusted proxy that strips the header from client requests (TENDERSCOUT_TLS_MODE=proxy).
`manage.py check --deploy --fail-level WARNING` passes against this module
(tools/check-deploy.sh).
"""

from django.core.exceptions import ImproperlyConfigured

from common.error_tracking import start as start_error_tracking
from config.settings.base import *  # noqa: F403
from config.settings.base import TENDERSCOUT_ENV

if not TENDERSCOUT_ENV.deployed:
    raise ImproperlyConfigured(
        "config.settings.production needs APP_ENV staging or production"
    )

start_error_tracking(TENDERSCOUT_ENV)  # off without SENTRY_DSN

SECURE_HSTS_SECONDS = 31_536_000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = (
    True  # check --deploy asks for it; submitting the domain is optional
)
SECURE_SSL_REDIRECT = True
if TENDERSCOUT_ENV.web.tls_mode == "proxy":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
