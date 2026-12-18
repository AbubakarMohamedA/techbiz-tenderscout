"""Rules across settings, and the safety rules for staging and production.

None of these rules is configurable, so a wrong setting cannot switch one off.
"""

from __future__ import annotations

from pathlib import Path

from common.config_types import EnvSettings
from common.crypto import parse_keys
from common.database_url import parse_database_url
from common.env_reader import EnvReader

MIN_SECRET_KEY_LENGTH = 50  # Django's own deploy check (security.W009)
MIN_SECRET_KEY_UNIQUE = 5  # same check: at least this many distinct characters
P = "TENDERSCOUT_"


def _urls(r: EnvReader, s: EnvSettings) -> None:
    if s.database_url:
        try:
            db = parse_database_url(s.database_url, Path("."))
        except ValueError as exc:
            r.problem(str(exc))
        else:
            if s.deployed and db["ENGINE"].endswith("sqlite3"):
                r.problem("DATABASE_URL must be PostgreSQL in staging and production")
    if s.redis_url and not s.redis_url.startswith(("redis://", "rediss://")):
        r.problem("REDIS_URL must be redis:// or rediss://")


def _features(r: EnvReader, s: EnvSettings) -> None:
    if s.crawl.max_delay_s < s.crawl.min_delay_s:
        r.problem("CRAWL_MAX_DELAY_S must not be below CRAWL_MIN_DELAY_S")
    if s.llm.production_mode != "off":
        if s.llm.auth_mode == "subscription" and not s.llm.oauth_token:
            r.problem(
                "CLAUDE_CODE_OAUTH_TOKEN or CLAUDE_CODE_OAUTH_TOKEN_FILE is required"
            )
        if s.llm.auth_mode == "api_key" and not s.llm.api_key:
            r.problem("ANTHROPIC_API_KEY or ANTHROPIC_API_KEY_FILE is required")
    if s.github.enabled:
        if not s.github.app_id:
            r.problem("GITHUB_APP_ID is required")
        if not s.github.private_key:
            r.problem(
                "GITHUB_APP_PRIVATE_KEY or GITHUB_APP_PRIVATE_KEY_FILE is required"
            )
        if not s.github.installation_id:
            r.problem("GITHUB_INSTALLATION_ID is required")


def _encryption_key(r: EnvReader, s: EnvSettings) -> None:
    if s.services.data_encryption_key:
        try:
            parse_keys(s.services.data_encryption_key)
        except ValueError as error:
            r.problem(f"DATA_ENCRYPTION_KEY {error}")


def _deployed(r: EnvReader, s: EnvSettings) -> None:
    web = s.web
    checks = [
        (bool(web.secret_key), f"{P}SECRET_KEY or {P}SECRET_KEY_FILE is required"),
        (bool(s.redis_url), "REDIS_URL or REDIS_URL_FILE is required"),
        # Object storage holds every document and pack (blueprint §7, FR-003).
        (bool(s.storage.bucket), "S3_BUCKET is required"),
        (bool(s.storage.access_key), "S3_ACCESS_KEY or S3_ACCESS_KEY_FILE is required"),
        (bool(s.storage.secret_key), "S3_SECRET_KEY or S3_SECRET_KEY_FILE is required"),
        (
            bool(s.services.data_encryption_key),
            "DATA_ENCRYPTION_KEY or DATA_ENCRYPTION_KEY_FILE is required",
        ),
        # Tender documents are opened in a container without secrets only (blueprint §16).
        (bool(s.safety.parser_socket), f"{P}PARSER_SOCKET is required"),
        (web.tls_mode != "off", f"{P}TLS_MODE must be service or proxy"),
        (bool(web.allowed_hosts), f"{P}ALLOWED_HOSTS is required"),
        ("*" not in web.allowed_hosts, f"{P}ALLOWED_HOSTS must not contain *"),
    ]
    r.problems.extend(message for ok, message in checks if not ok)
    if web.tls_mode == "proxy" and web.num_proxies < 1:
        r.problem(f"{P}NUM_PROXIES must be at least 1 when {P}TLS_MODE=proxy")


def check_rules(r: EnvReader, s: EnvSettings) -> None:
    _urls(r, s)
    _features(r, s)
    _encryption_key(r, s)
    if s.deployed:
        _deployed(r, s)
    key = s.web.secret_key
    if key and (
        len(key) < MIN_SECRET_KEY_LENGTH
        or len(set(key)) < MIN_SECRET_KEY_UNIQUE
        or key.startswith("django-insecure-")
    ):
        r.problem(
            f"{P}SECRET_KEY must hold at least {MIN_SECRET_KEY_LENGTH} characters, "
            f"{MIN_SECRET_KEY_UNIQUE} of them different, and not start with django-insecure-"
        )
