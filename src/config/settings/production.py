"""
Module name   : config.settings.production
Purpose       : Settings for the shared environments: test, UAT and production.
Description   : The same settings module and the same signed image run in test, UAT and
                production; only the environment values differ (config/environments/*.env
                plus mounted secrets; S3-SSC-09). Refuses CITIZEN_API_ENV=dev. Adds HSTS
                (one year, subdomains, preload), HTTPS redirect, and SECURE_PROXY_SSL_HEADER
                only when TLS ends at a trusted proxy that strips the header from client
                requests (TLS_MODE=proxy; 3D §5.3.5 "SecurityMiddleware"). manage.py check
                --deploy --fail-level WARNING passes against this module (3D §5.3.6;
                tools/check-deploy.sh).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 CFG-01      Requirements : REQ-TBD
Unit tests    : tools/check-deploy.sh; tools/build-release.sh --check (REL-01..REL-09)
Hard-coding approval : none (protocol values: HSTS max-age one year)
Security notes: S3-SEC-20, S3-SEC-26, S3-SSC-09
Sample execute: DJANGO_SETTINGS_MODULE=config.settings.production gunicorn -c gunicorn.conf.py

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from django.core.exceptions import ImproperlyConfigured

from config.settings.base import *  # noqa: F403
from config.settings.base import SERVICE_CONFIG

if not SERVICE_CONFIG.shared:
    raise ImproperlyConfigured(
        "config.settings.production needs CITIZEN_API_ENV test, uat or prod"
    )

SECURE_HSTS_SECONDS = 31_536_000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_SSL_REDIRECT = True
if SERVICE_CONFIG.tls_mode == "proxy":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
