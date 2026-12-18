"""What somebody with a copy of the database sees."""

from __future__ import annotations

from django.db import connection
from psycopg import sql


def in_database(table: str) -> str:
    """Every row of the table as PostgreSQL itself writes it, past the models."""
    query = sql.SQL("SELECT t::text FROM {} AS t").format(sql.Identifier(table))
    with connection.cursor() as cursor:
        cursor.execute(query)
        return "\n".join(row[0] for row in cursor.fetchall())
