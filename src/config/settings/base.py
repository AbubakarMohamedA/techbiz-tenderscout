"""Secure defaults shared by every environment; values from the environment and config/*.yaml.

TENDERSCOUT_ENV (environment variables, Appendix B) and TENDERSCOUT_CONFIG (config/*.yaml) are
loaded and checked before anything else: a missing or invalid value stops the process with a
message naming it (blueprint §18.3). DEBUG is False everywhere. Django login, sessions and the
admin are on, with a custom user model (tenderscout.User). DRF views are staff-only unless they
are on the reviewed public list. Logging is JSON to stdout with redaction.
"""

from __future__ import annotations

import os
import ssl
from pathlib import Path
from typing import Any

from django.utils.csp import CSP

from common.app_config import AppConfig, load_app_config
from common.config_types import EnvSettings
from common.database_url import parse_database_url
from common.env import load_env_settings
from common.llm_prices import check_llm_prices
from common.mail import check_receivers, mailers
from tenderscout.scheduling.schedules import beat_schedule

SRC_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = SRC_DIR.parent
TENDERSCOUT_ENV: EnvSettings = load_env_settings(os.environ)
TENDERSCOUT_CONFIG: AppConfig = load_app_config(
    Path(os.environ.get("TENDERSCOUT_CONFIG_DIR") or REPO_DIR / "config")
)
check_llm_prices(TENDERSCOUT_ENV, TENDERSCOUT_CONFIG)
check_receivers(TENDERSCOUT_ENV, TENDERSCOUT_CONFIG)
_env = TENDERSCOUT_ENV

# E-mail (FR-032, ADR 0038): the server of SMTP_*. Django's tests keep every e-mail in memory.
MAILERS = mailers(_env.notify.email)
DEFAULT_FROM_EMAIL = _env.notify.email.sender or "tenderscout@localhost"

SECRET_KEY = _env.web.secret_key
DEBUG = False
ALLOWED_HOSTS = list(_env.web.allowed_hosts)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "common",
    "health",
    "django.contrib.postgres",  # ArrayField lookups; migrations create pgvector (FR-002)
    "tenderscout.db",
]
AUTH_USER_MODEL = "tenderscout.User"

# Header middleware first, so responses returned early (pre-auth limit) carry them too.
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "common.middleware.RequestContextMiddleware",
    "common.middleware.PreAuthRateLimitMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
APPEND_SLASH = True  # the admin's own URLs end in "/"
TEMPLATES: list[dict[str, Any]] = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    }
]

DATABASES: dict[str, dict[str, Any]] = {
    "default": parse_database_url(_env.database_url, REPO_DIR)
    | {"CONN_MAX_AGE": _env.web.db_conn_max_age}
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Rate-limit counters: the shared Redis on staging and production, local memory in dev.
CACHES: dict[str, dict[str, Any]] = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
}
if _env.redis_url:
    CACHES["default"] = {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": _env.redis_url,
        "KEY_PREFIX": "tenderscout",
        # Short socket timeouts so a lost cache fails closed fast.
        "OPTIONS": {"socket_connect_timeout": 2, "socket_timeout": 2},
    }

# Stored in UTC, shown in Africa/Nairobi (blueprint §7).
LANGUAGE_CODE = "en"
USE_I18N = True
USE_TZ = True
TIME_ZONE = _env.tz

# Job queue, scheduler and run locks (FR-007, ADR 0011). REDIS_URL is required on the servers;
# without it (dev) they use the local Redis of tools/dev-redis.sh.
QUEUE_REDIS_URL = _env.redis_url or "redis://127.0.0.1:6390/0"
CELERY_BROKER_URL = QUEUE_REDIS_URL
if QUEUE_REDIS_URL.startswith("rediss://"):
    # Celery's Redis transport does not check the certificate unless told to.
    CELERY_BROKER_USE_SSL = {
        "ssl_cert_reqs": ssl.CERT_REQUIRED,
        "ssl_check_hostname": True,
    }
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULE = beat_schedule(
    _env.pipeline.main_run_cron,
    TENDERSCOUT_CONFIG.settings.schedule,
    _env.pipeline.egp_run_cron,
    backup_cron=TENDERSCOUT_CONFIG.settings.backup.cron,
)
# A job missed by more than an hour, because Beat was down, is not started late.
CELERY_BEAT_CRON_STARTING_DEADLINE = 60 * 60
CELERY_TASK_ROUTES = {
    "crawl.*": {"queue": "crawl"},
    "llm.*": {"queue": "llm"},
    "process.document": {"queue": "process"},  # parsing and OCR (§18.1, FR-019)
}
CELERY_TASK_IGNORE_RESULT = True
CELERY_RESULT_EXPIRES = None  # no results are stored, so Beat adds no clean-up job
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
# A job may wait for a long crawl; Redis must not hand it to a second worker meanwhile.
CELERY_BROKER_TRANSPORT_OPTIONS = {"visibility_timeout": 12 * 60 * 60}

# True in the test settings: the browser engine then opens 127.0.0.1 only (ADR 0031).
PORTALS_LOOPBACK_ONLY = False

STATIC_URL = "/static/"
STATIC_ROOT = REPO_DIR / "build" / "static"

# Request limits.
DATA_UPLOAD_MAX_MEMORY_SIZE = 2_621_440
DATA_UPLOAD_MAX_NUMBER_FIELDS = 1000

# Sessions and CSRF (ADR 0005): secure, HTTP-only cookies; a working day of login at most.
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 8 * 60 * 60
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.PBKDF2PasswordHasher"]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{name}"}
    for name in (
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
]

# Transport and headers. HSTS and the HTTPS redirect are in config.settings.production.
SECURE_CONTENT_TYPE_NOSNIFF = True
# same-origin, not no-referrer: under no-referrer browsers send "Origin: null" on form posts
# and Django's CSRF check refuses the admin login (ADR 0005).
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SECURE_CSP = {
    "default-src": [CSP.SELF],
    "object-src": [CSP.NONE],
    "base-uri": [CSP.NONE],
    "form-action": [CSP.SELF],
    "frame-ancestors": [CSP.NONE],
}

REST_FRAMEWORK: dict[str, Any] = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication"
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAdminUser"],
    "DEFAULT_THROTTLE_CLASSES": ["common.throttling.UserRateThrottle"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_CONTENT_NEGOTIATION_CLASS": "common.http.JsonOnlyNegotiation",
    "EXCEPTION_HANDLER": "common.problems.problem_exception_handler",
    "NUM_PROXIES": _env.web.num_proxies,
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
    "root": {"handlers": ["stdout"], "level": _env.web.log_level},
    "loggers": {
        # No mail_admins, and no runserver lines with query strings (the access log in
        # common.middleware replaces them).
        "django": {"handlers": ["stdout"], "level": "WARNING", "propagate": False},
        "django.server": {"handlers": ["null"], "propagate": False},
        "django.request": {
            "handlers": ["stdout"],
            "level": "ERROR",
            "propagate": False,
        },
        "tenderscout": {
            "handlers": ["stdout"],
            "level": _env.web.log_level,
            "propagate": False,
        },
    },
}
