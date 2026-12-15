"""
Module name   : config.settings.base
Purpose       : Secure defaults shared by every environment; values from the environment only.
Description   : SERVICE_CONFIG = load_service_config(os.environ) is checked before anything
                else; a missing or unsafe value stops the process (3D §4.6, §5.3.2). No secret
                has a default: the secret key and passwords come from mounted files
                (*_FILE; S3-SEC-27). DEBUG is False in every environment (3D §4.12 B-11).
                DRF is deny by default (IsAuthenticated + ScopePolicy; S3-SEC-12) with one
                Problem Details exception handler (S3-API-09), JSON only, URL path versioning
                (v1), the ICTA throttles (S3-SEC-16) and NUM_PROXIES for the client address.
                SecurityMiddleware, Django's CSP middleware and the request-context middleware
                set nosniff, HSTS, CSP default-src 'none', no-store and X-Request-ID
                (S3-SEC-20, S3-API-17). Logging is JSON to stdout with no e-mail handler
                (3D §5.3.5 "Logging"). Admin, sessions, auth models and templates are not
                installed: the API needs none of them (3D §5.3.5 "Admin").
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 CFG-01      Requirements : REQ-TBD
Unit tests    : src/common/tests/test_env.py (UT-040..UT-055); tools/check-deploy.sh (check --deploy)
Hard-coding approval : HC-006 (request body 100 kB), HC-001 (defaults via common.env)
Security notes: S3-SEC-12, S3-SEC-16, S3-SEC-20, S3-SEC-26, S3-SEC-27, S3-API-09, S3-API-13
Sample execute: DJANGO_SETTINGS_MODULE=config.settings.production python src/manage.py check --deploy

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from django.utils.csp import CSP

from common.config_types import ServiceConfig
from common.env import load_service_config

SRC_DIR = Path(__file__).resolve().parent.parent.parent
SERVICE_CONFIG: ServiceConfig = load_service_config(os.environ)
_cfg = SERVICE_CONFIG

SECRET_KEY = _cfg.secret_key
DEBUG = False
ALLOWED_HOSTS = list(_cfg.allowed_hosts)
PROBLEM_BASE_URL = _cfg.problem_base_url

INSTALLED_APPS = [
    "rest_framework",
    "common",
    "applications",
    "health",
]

# Header middleware first, so responses returned early (pre-auth limit) carry them too.
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "common.middleware.RequestContextMiddleware",
    "common.middleware.PreAuthRateLimitMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
APPEND_SLASH = False
TEMPLATES: list[dict[str, Any]] = []

# Data: stored procedures only (ADR 0002). The memory driver needs no database (dev only).
DATABASES: dict[str, dict[str, Any]] = {}
if _cfg.data_driver == "sql":
    _db = _cfg.database
    _options: dict[str, Any] = {
        "sslmode": _db.ssl_mode,
        "connect_timeout": 3,
    }  # D-14: HC-001
    if _db.ssl_root_cert:
        _options["sslrootcert"] = _db.ssl_root_cert
    DATABASES["default"] = {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": _db.host,
        "PORT": _db.port,
        "NAME": _db.name,
        "USER": _db.user,
        "PASSWORD": _db.password,
        "CONN_MAX_AGE": _db.conn_max_age,
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": _options,
    }

# Rate-limit counters: one shared Redis over TLS in shared environments (common.env).
CACHES: dict[str, dict[str, Any]] = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
}
if _cfg.cache_url:
    CACHES["default"] = {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": _cfg.cache_url,
        "KEY_PREFIX": "citizen-api",
        # Short socket timeouts so a lost cache fails closed fast (D-14: HC-001).
        "OPTIONS": {
            "socket_connect_timeout": 2,
            "socket_timeout": 2,
            **({"password": _cfg.cache_password} if _cfg.cache_password else {}),
        },
    }

# English and Kiswahili (3D §4.8, §5.3.9). Times in UTC (3D §4.5).
LANGUAGE_CODE = "en"
LANGUAGES = [("en", "English"), ("sw", "Kiswahili")]
USE_I18N = True
USE_TZ = True
TIME_ZONE = "UTC"
LOCALE_PATHS = [SRC_DIR / "common" / "locale"]

# Request limits (3D §5.3.5 "Uploads"; D-14: HC-006).
DATA_UPLOAD_MAX_MEMORY_SIZE = 102_400  # D-14: HC-006
DATA_UPLOAD_MAX_NUMBER_FIELDS = 100  # D-14: HC-006
FILE_UPLOAD_MAX_MEMORY_SIZE = 102_400  # D-14: HC-006

# Transport and headers (3D §5.3.5; S3-SEC-20, S3-API-17). HSTS also at the edge.
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "no-referrer"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SECURE_CSP = {"default-src": [CSP.NONE], "frame-ancestors": [CSP.NONE]}
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_HTTPONLY = True

REST_FRAMEWORK: dict[str, Any] = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["common.auth.IdpJwtAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
        "common.permissions.ScopePolicy",
    ],
    "DEFAULT_THROTTLE_CLASSES": [
        "common.throttling.ClientRateThrottle",
        "common.throttling.UserRateThrottle",
    ],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_CONTENT_NEGOTIATION_CLASS": "common.http.JsonOnlyNegotiation",
    "DEFAULT_VERSIONING_CLASS": "rest_framework.versioning.URLPathVersioning",
    "ALLOWED_VERSIONS": ["v1"],
    "EXCEPTION_HANDLER": "common.problems.problem_exception_handler",
    # Lists page in the stored procedure (keyset); no queryset paginator (ADR 0003).
    "DEFAULT_PAGINATION_CLASS": None,
    "UNAUTHENTICATED_USER": None,
    "NUM_PROXIES": _cfg.num_proxies,
    "UNICODE_JSON": True,
    "COMPACT_JSON": True,
}

LOGGING: dict[str, Any] = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"json": {"()": "common.logging.JsonFormatter"}},
    "handlers": {
        "stdout": {
            "class": "logging.StreamHandler",
            "formatter": "json",
            "stream": "ext://sys.stdout",
        },
        "null": {"class": "logging.NullHandler"},
    },
    "root": {"handlers": ["stdout"], "level": _cfg.log_level},
    "loggers": {
        # Replace Django's defaults: no mail_admins (3D §5.3.5), no runserver lines with
        # query strings (the access log in common.middleware replaces them).
        "django": {"handlers": ["stdout"], "level": "WARNING", "propagate": False},
        "django.server": {"handlers": ["null"], "propagate": False},
        "django.request": {
            "handlers": ["stdout"],
            "level": "ERROR",
            "propagate": False,
        },
        "citizen_api": {
            "handlers": ["stdout"],
            "level": _cfg.log_level,
            "propagate": False,
        },
    },
}
