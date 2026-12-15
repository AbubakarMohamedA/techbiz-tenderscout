"""
Module name   : common.env
Purpose       : Read and check the service settings from the environment before Django starts.
Description   : load_service_config() turns CITIZEN_API_* variables into one frozen
                ServiceConfig, or raises ConfigError listing every problem by key name (never
                the value). Secrets are read from mounted files named by *_FILE variables,
                never from the variables themselves (3D §4.6; S3-SEC-27). The rules the
                service refuses to start without (HC-004) are fixed here, so a wrong setting
                cannot switch them off: shared environments (test, uat, prod) need the SQL
                driver, verify-full TLS to the database, an https IdP, TLS in front of the
                process, a TLS cache and a secret key file (S3-SEC-20, S3-SEC-26, S3-ARC-12).
                read_env_file() parses the non-secret files in config/environments/.
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 CFG-01      Requirements : REQ-TBD
Unit tests    : src/common/tests/test_env.py (UT-040..UT-055)
Hard-coding approval : HC-001 (defaults), HC-004 (ceilings and shared-environment rules)
Security notes: S3-SEC-20, S3-SEC-26, S3-SEC-27, S3-ARC-12, S3-IAM-04, S3-SEC-16
Sample execute: load_service_config(os.environ)

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

import re
import secrets
from collections.abc import Mapping
from pathlib import Path

from common.config_types import (
    SHARED_ENVIRONMENTS,
    AuthConfig,
    DatabaseConfig,
    LimitsConfig,
    ServiceConfig,
)

PREFIX = "CITIZEN_API_"
ENVIRONMENTS = ("dev", "test", "uat", "prod")
ALLOWED_ALGORITHMS = frozenset({"RS256", "PS256", "ES256", "EdDSA"})  # D-14: HC-004
MAX_TOKEN_AGE_MIN = 60  # D-14: HC-004 (S3-IAM-04)
MAX_CLIENT_PER_MIN = 1000  # D-14: HC-004 [ERP Annex 3 §3.2.4, p.39]
MAX_USER_PER_MIN = 100  # D-14: HC-004
MAX_IP_PER_MIN = 1000  # D-14: HC-004
MAX_PAGE_SIZE = 100  # D-14: HC-004 (S3-API-16)
MIN_SECRET_KEY_LENGTH = 50  # Django's own deploy check (security.W009)
_LINE = re.compile(r"^([A-Z][A-Z0-9_]*)=(.*)$")


class ConfigError(Exception):
    """Settings are missing or unsafe. Carries key names only, never values."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("Invalid service settings: " + "; ".join(problems))
        self.problems = problems


def read_env_file(path: Path) -> dict[str, str]:
    """Parse KEY=value lines; '#' comments and blank lines are skipped. No expansion."""
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = _LINE.match(line)
        if match is None:
            raise ConfigError([f"{path.name}: unreadable line"])
        values[match.group(1)] = match.group(2).strip().strip('"')
    return values


class _Reader:
    """Typed access to CITIZEN_API_* values that collects problems instead of failing early."""

    def __init__(self, environ: Mapping[str, str]) -> None:
        self._environ = environ
        self.problems: list[str] = []

    def text(self, key: str, default: str | None = None) -> str:
        value = self._environ.get(PREFIX + key, "").strip()
        if value:
            return value
        if default is None:
            self.problems.append(f"{PREFIX}{key} is required")
            return ""
        return default

    def integer(self, key: str, default: int, low: int, high: int) -> int:
        raw = self.text(key, str(default))
        if not re.fullmatch(r"[0-9]{1,9}", raw) or not low <= int(raw) <= high:
            self.problems.append(f"{PREFIX}{key} must be an integer {low}..{high}")
            return default
        return int(raw)

    def choice(self, key: str, options: tuple[str, ...], default: str | None) -> str:
        value = self.text(key, default)
        if value and value not in options:
            self.problems.append(f"{PREFIX}{key} must be one of {', '.join(options)}")
        return value

    def secret_file(self, key: str, required: bool) -> str:
        """Read the secret from the file named by <key>_FILE; never from the variable itself."""
        if self._environ.get(PREFIX + key, ""):
            self.problems.append(
                f"{PREFIX}{key} must not hold a secret: use {key}_FILE"
            )
        path = self._environ.get(f"{PREFIX}{key}_FILE", "").strip()
        if not path:
            if required:
                self.problems.append(f"{PREFIX}{key}_FILE is required")
            return ""
        try:
            value = Path(path).read_text(encoding="utf-8").strip()
        except OSError:
            self.problems.append(f"{PREFIX}{key}_FILE cannot be read")
            return ""
        if not value:
            self.problems.append(f"{PREFIX}{key}_FILE is empty")
        return value


def _database(r: _Reader, driver: str) -> DatabaseConfig:
    sql = driver == "sql"
    return DatabaseConfig(
        host=r.text("DB_HOST", None if sql else ""),
        port=r.integer("DB_PORT", 5432, 1, 65535),
        name=r.text("DB_NAME", None if sql else ""),
        user=r.text("DB_USER", None if sql else ""),
        password=r.secret_file("DB_PASSWORD", required=False),
        ssl_mode=r.choice("DB_SSL_MODE", ("disable", "verify-full"), "verify-full"),
        ssl_root_cert=r.text("DB_SSL_ROOT_CERT", ""),
        conn_max_age=r.integer("DB_CONN_MAX_AGE", 60, 0, 600),  # D-14: HC-001
    )


def _auth(r: _Reader) -> AuthConfig:
    algorithms = tuple(a.strip() for a in r.text("AUTH_ALGORITHMS", "ES256").split(","))
    if not algorithms or not set(algorithms) <= ALLOWED_ALGORITHMS:
        r.problems.append(
            f"{PREFIX}AUTH_ALGORITHMS allows only RS256, PS256, ES256, EdDSA"
        )
    jwks_url = r.text("AUTH_JWKS_URL", "")
    jwks_file = r.text("AUTH_JWKS_FILE", "")
    if bool(jwks_url) == bool(jwks_file):
        r.problems.append(
            f"{PREFIX}AUTH_JWKS_URL or AUTH_JWKS_FILE (exactly one) is required"
        )
    return AuthConfig(
        issuer=r.text("AUTH_ISSUER"),
        audience=r.text("AUTH_AUDIENCE"),
        jwks_url=jwks_url,
        jwks_file=jwks_file,
        algorithms=algorithms,
        token_type=r.text("AUTH_TOKEN_TYPE", "at+jwt"),
        max_token_age_min=r.integer("AUTH_MAX_TOKEN_AGE_MIN", 60, 1, MAX_TOKEN_AGE_MIN),
    )


def _limits(r: _Reader) -> LimitsConfig:
    page_max = r.integer("PAGE_SIZE_MAX", 100, 1, MAX_PAGE_SIZE)  # D-14: HC-001
    return LimitsConfig(
        ip_per_min=r.integer("RATE_LIMIT_IP_PER_MIN", 1000, 1, MAX_IP_PER_MIN),
        client_per_min=r.integer(
            "RATE_LIMIT_CLIENT_PER_MIN", 1000, 1, MAX_CLIENT_PER_MIN
        ),
        user_per_min=r.integer("RATE_LIMIT_USER_PER_MIN", 100, 1, MAX_USER_PER_MIN),
        page_size_default=r.integer("PAGE_SIZE_DEFAULT", 20, 1, page_max),
        page_size_max=page_max,
    )


def _shared_rules(config: ServiceConfig) -> list[str]:
    """Rules for test, UAT and production (D-14: HC-004). None of them is configurable."""
    problems: list[str] = []
    checks = [
        (config.data_driver == "sql", "DATA_DRIVER must be sql (no fake backend)"),
        (config.database.ssl_mode == "verify-full", "DB_SSL_MODE must be verify-full"),
        (config.auth.jwks_url.startswith("https://"), "AUTH_JWKS_URL must be https"),
        (not config.auth.jwks_file, "AUTH_JWKS_FILE is for dev only"),
        (config.auth.issuer.startswith("https://"), "AUTH_ISSUER must be https"),
        (config.tls_mode in ("service", "proxy"), "TLS_MODE must be service or proxy"),
        (config.cache_url.startswith("rediss://"), "CACHE_URL must be rediss:// (TLS)"),
        (
            config.problem_base_url.startswith("https://"),
            "PROBLEM_BASE_URL must be https",
        ),
        (bool(config.allowed_hosts), "ALLOWED_HOSTS is required"),
        ("*" not in config.allowed_hosts, "ALLOWED_HOSTS must not contain *"),
        (bool(config.database.password), "DB_PASSWORD_FILE is required"),
    ]
    problems += [PREFIX + message for ok, message in checks if not ok]
    if config.tls_mode == "proxy" and config.num_proxies < 1:
        problems.append(f"{PREFIX}NUM_PROXIES must be at least 1 when TLS_MODE=proxy")
    return problems


def load_service_config(environ: Mapping[str, str]) -> ServiceConfig:
    """Build the ServiceConfig or raise ConfigError naming every problem."""
    r = _Reader(environ)
    env = r.choice("ENV", ENVIRONMENTS, None)
    shared = env in SHARED_ENVIRONMENTS
    driver = r.choice("DATA_DRIVER", ("memory", "sql"), "sql")
    secret_key = r.secret_file("SECRET_KEY", required=shared)
    if not secret_key and not shared:
        secret_key = secrets.token_urlsafe(
            64
        )  # dev only: a new key per process, never stored
    if len(secret_key) < MIN_SECRET_KEY_LENGTH:
        r.problems.append(f"{PREFIX}SECRET_KEY_FILE must hold at least 50 characters")
    hosts = tuple(
        h.strip() for h in r.text("ALLOWED_HOSTS", "").split(",") if h.strip()
    )
    config = ServiceConfig(
        env=env,
        secret_key=secret_key,
        allowed_hosts=hosts,
        source_system=r.text("SOURCE_SYSTEM", "mcda-citizen-api"),
        problem_base_url=r.text("PROBLEM_BASE_URL").rstrip("/"),
        tls_mode=r.choice("TLS_MODE", ("off", "service", "proxy"), None),
        num_proxies=r.integer("NUM_PROXIES", 0, 0, 5),
        log_level=r.choice("LOG_LEVEL", ("DEBUG", "INFO", "WARNING", "ERROR"), "INFO"),
        data_driver=driver,
        cache_url=r.text("CACHE_URL", ""),
        cache_password=r.secret_file("CACHE_PASSWORD", required=False),
        database=_database(r, driver),
        auth=_auth(r),
        limits=_limits(r),
    )
    if shared:
        r.problems += _shared_rules(config)
    elif driver == "memory" and env != "dev":
        r.problems.append(f"{PREFIX}DATA_DRIVER=memory is allowed in dev only")
    if r.problems:
        raise ConfigError(r.problems)
    return config
