"""DATABASE_URL (Appendix B) becomes Django's DATABASES entry; errors never echo the URL."""

from __future__ import annotations

from pathlib import Path

import pytest

from common.database_url import parse_database_url

pytestmark = pytest.mark.fr("FR-001")


def test_postgresql_url() -> None:
    db = parse_database_url(
        "postgresql://ts_app:p%40ss@db.internal:6543/tenderscout?sslmode=verify-full",
        Path("/repo"),
    )
    assert db["ENGINE"] == "django.db.backends.postgresql"
    assert (db["HOST"], db["PORT"], db["NAME"]) == ("db.internal", 6543, "tenderscout")
    assert (db["USER"], db["PASSWORD"]) == ("ts_app", "p@ss")
    assert db["OPTIONS"]["sslmode"] == "verify-full"
    assert db["OPTIONS"]["connect_timeout"] == 3
    assert db["CONN_HEALTH_CHECKS"] is True


def test_postgres_alias_and_default_port() -> None:
    db = parse_database_url("postgres://u@localhost/x", Path("/repo"))
    assert db["PORT"] == 5432
    assert db["PASSWORD"] == ""


def test_sqlite_relative_path_is_under_the_repository() -> None:
    db = parse_database_url("sqlite:///build/dev.sqlite3", Path("/repo"))
    assert db["ENGINE"] == "django.db.backends.sqlite3"
    assert db["NAME"] == "/repo/build/dev.sqlite3"


def test_sqlite_in_memory_and_absolute() -> None:
    assert parse_database_url("sqlite:///:memory:", Path("/r"))["NAME"] == ":memory:"
    assert parse_database_url("sqlite:////srv/x.db", Path("/r"))["NAME"] == "/srv/x.db"


@pytest.mark.parametrize(
    "url",
    [
        "mysql://u:secretpw@h/db",
        "postgresql://u:secretpw@h",
        "postgresql://u:secretpw@h:notaport/db",
        "postgresql://u:secretpw@h/db?sslmode=sometimes",
        "postgresql://u:secretpw@h/db?unknown=1",
        "sqlite://",
    ],
)
def test_bad_urls_are_refused_without_echoing_them(url: str) -> None:
    with pytest.raises(ValueError) as caught:
        parse_database_url(url, Path("/repo"))
    assert "secretpw" not in str(caught.value)
