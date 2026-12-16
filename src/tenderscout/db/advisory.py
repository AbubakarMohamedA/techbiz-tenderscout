"""PostgreSQL advisory locks: the one place outside migrations with a raw query.

Django's models cannot take an advisory lock, so this is the reviewed exception to ADR 0002 that
the Semgrep rule `ts-cursor-outside-migrations` asks for: fixed SQL, bound parameters only.
"""

from __future__ import annotations

from django.db import connection


def lock_for_transaction(space: int, key: int) -> None:
    """Wait for the lock (space, key); PostgreSQL releases it when the transaction ends."""
    # nosemgrep: semgrep.ts-cursor-outside-migrations
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", [space, key])
