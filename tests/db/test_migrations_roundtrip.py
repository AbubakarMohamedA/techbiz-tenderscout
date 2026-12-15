"""`manage.py migrate` builds the schema on an empty database and every migration reverses back
to zero cleanly; `makemigrations --check` finds nothing missing."""

from __future__ import annotations

from io import StringIO

import pytest
from django.core.management import call_command
from django.db import connection

from tests.db.blueprint_sql import blueprint_tables

pytestmark = pytest.mark.fr("FR-002")

# Reverse order of dependency: migrating tenderscout to zero also unapplies admin, whose
# log entries point at the user model.
APPS_TO_ZERO = ("tenderscout", "admin", "sessions", "auth", "contenttypes")


def _tables() -> set[str]:
    return set(connection.introspection.table_names())


def _has_vector_extension() -> bool:
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
        return cursor.fetchone() is not None


def _migrate_to_zero() -> None:
    for app in APPS_TO_ZERO:
        call_command("migrate", app, "zero", verbosity=0)


@pytest.mark.django_db(transaction=True)
def test_migrate_down_to_zero_and_up_again_on_an_empty_database() -> None:
    expected = set(blueprint_tables()) | {"app_user", "django_session"}
    assert expected <= _tables()

    _migrate_to_zero()
    assert _tables() == {"django_migrations"}, "tables left after migrating to zero"
    assert not _has_vector_extension()

    call_command("migrate", verbosity=0)  # from an empty database
    assert expected <= _tables()
    assert _has_vector_extension()

    _migrate_to_zero()
    assert _tables() == {"django_migrations"}
    call_command("migrate", verbosity=0)  # leave the schema for the other tests
    assert expected <= _tables()


@pytest.mark.django_db
def test_makemigrations_check_finds_nothing_missing() -> None:
    out = StringIO()
    call_command("makemigrations", "--check", "--dry-run", stdout=out)
    assert "No changes detected" in out.getvalue()


@pytest.mark.django_db
def test_the_tests_run_on_postgresql_16() -> None:
    assert connection.vendor == "postgresql"
    with connection.cursor() as cursor:
        cursor.execute("SHOW server_version_num")
        row = cursor.fetchone()
    assert row is not None
    assert int(row[0]) // 10_000 == 16
