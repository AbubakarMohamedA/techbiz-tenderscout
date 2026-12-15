"""
Module name   : common.db
Purpose       : The only place that runs SQL: call one stored procedure with bound parameters.
Description   : Procedure describes a PostgreSQL function by schema-qualified name, result
                columns and parameter count; its SQL text is built once, when the module that
                declares it loads, from names checked against a strict pattern, with one %s
                placeholder per parameter. Values are passed separately to cursor.execute()
                and never formatted into the text (3D §4.4 item 2, §5.3.3; S3-SEC-06; Std Annex
                9, p.141). psycopg 3 has no callproc(), so "SELECT ... FROM schema.usp_x(%s, ...)"
                is the call (ADR 0002). Database failures become DatabaseUnavailable (503
                MAINTENANCE) for connection and capacity errors (SQLSTATE classes 08, 53, 57)
                or are re-raised for the 500 handler; the SQLSTATE goes to the log only
                (S3-SEC-21). The Semgrep rules kit-cursor-outside-db and kit-sql-string-build
                keep every other module away from cursors and SQL strings.
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 DB-10       Requirements : REQ-TBD
Unit tests    : src/common/tests/test_db.py (UT-080..UT-086); tests/integration/test_sql_repository.py (IT-120..IT-126)
Hard-coding approval : none
Security notes: S3-SEC-06, S3-SEC-21, S3-SEC-23
Sample execute: Procedure("core.usp_health_ping", ("ok",), 0).fetch_all([])

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from django.db import DatabaseError, connection

from common.errors import DatabaseUnavailable

_PROCEDURE = re.compile(r"^[a-z][a-z0-9_]{0,30}\.usp_[a-z0-9_]{1,50}$")
_COLUMN = re.compile(r"^[a-z][a-z0-9_]{0,62}$")
_UNAVAILABLE_CLASSES = ("08", "53", "57")
MAX_PARAMETERS = 20  # far above any procedure in this service


def sql_state(exc: BaseException) -> str | None:
    """The SQLSTATE of a psycopg error wrapped by Django, if there is one."""
    cause = exc.__cause__ if exc.__cause__ is not None else exc
    state = getattr(cause, "sqlstate", None)
    return state if isinstance(state, str) else None


@dataclass(frozen=True)
class Procedure:
    name: str
    columns: tuple[str, ...]
    arity: int
    sql: str = field(init=False)

    def __post_init__(self) -> None:
        if not _PROCEDURE.fullmatch(self.name):
            raise ValueError("procedure name must be <schema>.usp_<name>")
        if not self.columns or not all(_COLUMN.fullmatch(c) for c in self.columns):
            raise ValueError("result columns must be plain lower-case names")
        if not 0 <= self.arity <= MAX_PARAMETERS:
            raise ValueError("arity must be 0..20")
        placeholders = ", ".join(["%s"] * self.arity)
        cols = ", ".join(self.columns)
        # The alias list names the result columns of table and scalar functions alike.
        text = f"SELECT {cols} FROM {self.name}({placeholders}) AS r({cols})"  # noqa: S608 - names checked above; values are bound
        object.__setattr__(self, "sql", text)

    def fetch_all(self, params: Sequence[Any]) -> list[dict[str, Any]]:
        """Run the procedure; rows as dicts keyed by the declared columns."""
        if len(params) != self.arity:
            raise ValueError(f"{self.name} takes {self.arity} parameters")
        try:
            with connection.cursor() as cursor:
                cursor.execute(self.sql, list(params))
                rows = cursor.fetchall()
        except DatabaseError as exc:
            state = sql_state(exc)
            if state is None or state[:2] in _UNAVAILABLE_CLASSES:
                raise DatabaseUnavailable(state) from exc
            raise
        return [dict(zip(self.columns, row, strict=True)) for row in rows]
