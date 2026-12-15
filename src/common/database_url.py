"""Turn DATABASE_URL (blueprint Appendix B) into Django's DATABASES["default"] entry.

postgresql:// (or postgres://) is the database of the bot. sqlite:/// is accepted here so a
developer can run without a database server; common.env refuses it on staging and production.
Errors describe the problem and never repeat the URL, which may hold a password.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, unquote, urlsplit

POSTGRES_SCHEMES = ("postgresql", "postgres")
SSL_MODES = ("disable", "allow", "prefer", "require", "verify-ca", "verify-full")
CONNECT_TIMEOUT_S = 3
_QUERY_KEYS = ("sslmode", "sslrootcert", "connect_timeout")


def _postgres(url: str) -> dict[str, Any]:
    parts = urlsplit(url)
    try:
        port = parts.port or 5432
    except ValueError:
        raise ValueError("DATABASE_URL has an invalid port") from None
    name = unquote(parts.path.lstrip("/"))
    if not parts.hostname or not name:
        raise ValueError("DATABASE_URL must name a host and a database")
    options: dict[str, Any] = {"connect_timeout": CONNECT_TIMEOUT_S}
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        if key not in _QUERY_KEYS:
            raise ValueError(f"DATABASE_URL may only set {', '.join(_QUERY_KEYS)}")
        if key == "sslmode" and value not in SSL_MODES:
            raise ValueError(
                f"DATABASE_URL sslmode must be one of {', '.join(SSL_MODES)}"
            )
        if key == "connect_timeout" and not value.isdigit():
            raise ValueError("DATABASE_URL connect_timeout must be a whole number")
        options[key] = int(value) if key == "connect_timeout" else value
    return {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": parts.hostname,
        "PORT": port,
        "NAME": name,
        "USER": unquote(parts.username or ""),
        "PASSWORD": unquote(parts.password or ""),
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": options,
    }


def _sqlite(url: str, base_dir: Path) -> dict[str, Any]:
    path = url.removeprefix("sqlite:///")
    if not path:
        raise ValueError("DATABASE_URL sqlite:/// needs a file path or :memory:")
    if path != ":memory:" and not path.startswith("/"):
        path = str(base_dir / path)
    return {"ENGINE": "django.db.backends.sqlite3", "NAME": path}


def parse_database_url(url: str, base_dir: Path) -> dict[str, Any]:
    """Relative SQLite paths are taken from base_dir (the repository root)."""
    scheme = url.split("://", 1)[0].lower()
    if scheme in POSTGRES_SCHEMES:
        return _postgres(url)
    if url.startswith("sqlite:///"):
        return _sqlite(url, base_dir)
    raise ValueError("DATABASE_URL must be postgresql://… (or sqlite:///… in dev)")
