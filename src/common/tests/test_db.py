"""
Module name   : common.tests.test_db
Purpose       : Unit tests for the stored-procedure call helper (UT-080..UT-086).
Description   : Names are checked when a Procedure is declared; the SQL text has only %s
                placeholders and values travel separately; connection and capacity failures
                become DatabaseUnavailable; other database errors are re-raised for the 500
                handler (3D §4.4, §5.3.3; S3-SEC-06, S3-SEC-21). Uses a fake cursor: the
                real database is covered by tests/integration (IT-120..IT-126).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 DB-10       Requirements : REQ-TBD
Unit tests    : (this file)
Hard-coding approval : none
Sample execute: .venv/bin/pytest src/common/tests/test_db.py

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from __future__ import annotations

from typing import Any

import pytest
from django.db import DatabaseError

from common import db
from common.errors import DatabaseUnavailable


class _Cursor:
    def __init__(
        self,
        rows: list[tuple[Any, ...]] | None = None,
        error: BaseException | None = None,
    ) -> None:
        self.rows = rows or []
        self.error = error
        self.calls: list[tuple[str, list[Any]]] = []

    def __enter__(self) -> _Cursor:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def execute(self, sql: str, params: list[Any]) -> None:
        self.calls.append((sql, params))
        if self.error is not None:
            raise self.error

    def fetchall(self) -> list[tuple[Any, ...]]:
        return self.rows


class _Connection:
    def __init__(self, cursor: _Cursor) -> None:
        self._cursor = cursor

    def cursor(self) -> _Cursor:
        return self._cursor


class _PgError(Exception):
    def __init__(self, sqlstate: str | None) -> None:
        super().__init__("detail text that must not leak")
        self.sqlstate = sqlstate


def _wrapped(sqlstate: str | None) -> DatabaseError:
    error = DatabaseError("wrapped")
    error.__cause__ = _PgError(sqlstate)
    return error


@pytest.mark.parametrize(
    ("name", "columns", "arity"),
    [
        ("usp_no_schema", ("a",), 0),
        ("core.select_all; drop", ("a",), 0),
        ("core.usp_x", (), 0),
        ("core.usp_x", ("A b",), 0),
        ("core.usp_x", ("a",), 21),
    ],
)
def test_ut080_bad_declarations_are_refused(
    name: str, columns: tuple[str, ...], arity: int
) -> None:
    with pytest.raises(ValueError):
        db.Procedure(name, columns, arity)


def test_ut081_sql_text_has_placeholders_only() -> None:
    proc = db.Procedure("core.usp_demo", ("a", "b"), 3)
    assert proc.sql == "SELECT a, b FROM core.usp_demo(%s, %s, %s) AS r(a, b)"


def test_ut082_values_are_bound_not_formatted(monkeypatch: pytest.MonkeyPatch) -> None:
    cursor = _Cursor(rows=[(1, "x")])
    monkeypatch.setattr(db, "connection", _Connection(cursor))
    proc = db.Procedure("core.usp_demo", ("a", "b"), 1)
    rows = proc.fetch_all(["'; DROP TABLE core.application; --"])
    assert rows == [{"a": 1, "b": "x"}]
    sql, params = cursor.calls[0]
    assert "DROP" not in sql
    assert params == ["'; DROP TABLE core.application; --"]


def test_ut083_wrong_parameter_count_is_refused() -> None:
    with pytest.raises(ValueError):
        db.Procedure("core.usp_demo", ("a",), 2).fetch_all([1])


@pytest.mark.parametrize("state", ["08006", "53300", "57014", None])
def test_ut084_unavailable_states_become_maintenance(
    monkeypatch: pytest.MonkeyPatch, state: str | None
) -> None:
    monkeypatch.setattr(db, "connection", _Connection(_Cursor(error=_wrapped(state))))
    with pytest.raises(DatabaseUnavailable) as caught:
        db.Procedure("core.usp_demo", ("a",), 0).fetch_all([])
    assert caught.value.sql_state == state
    assert caught.value.code == "MAINTENANCE"


def test_ut085_other_database_errors_are_re_raised(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(db, "connection", _Connection(_Cursor(error=_wrapped("22023"))))
    with pytest.raises(DatabaseError):
        db.Procedure("core.usp_demo", ("a",), 0).fetch_all([])


def test_ut086_sql_state_reads_the_cause() -> None:
    assert db.sql_state(_wrapped("42501")) == "42501"
    assert db.sql_state(ValueError()) is None
