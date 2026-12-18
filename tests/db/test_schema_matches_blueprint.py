"""Every table and column of the blueprint's SQL (§7, §7.1 and the tables defined next to their
features) exists in PostgreSQL with the same name, type, NOT NULL and DEFAULT."""

from __future__ import annotations

import pytest
from django.db import connection

from tests.db.blueprint_sql import ADDED_COLUMNS, ENCRYPTED, blueprint_tables

pytestmark = [pytest.mark.fr("FR-002"), pytest.mark.django_db]

# Tables defined outside §7 (the FR's notes: build them all now).
OUTSIDE_SECTION_7 = {
    "llm_task",  # §5.4.1
    "requirement_pattern",  # §5.4.2
    "processing_ledger",  # §8.4
    "tender_link",  # §8.6
    "pe_website",  # §9.6
    "pe_registration_info",  # §9.6
    "tender_score",  # §11.9
    "capability",  # §12.2
    "library_section",  # §13.9
    "method_checklist_item",  # §15.10
    "tender_checklist_diff",  # §15.10
}
SECTION_7_1 = {
    "tender_fact",
    "source_citation",
    "open_question",
    "tender_lot",
    "evaluation_table",
    "evaluation_criterion",
    "known_template",
}

_COLUMNS_SQL = """
    SELECT c.relname, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull,
           a.atthasdef OR a.attidentity <> ''
    FROM pg_attribute a
    JOIN pg_class c ON c.oid = a.attrelid
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relkind = 'r' AND a.attnum > 0 AND NOT a.attisdropped
"""


def _database_columns() -> dict[str, dict[str, tuple[str, bool, bool]]]:
    with connection.cursor() as cursor:
        cursor.execute(_COLUMNS_SQL)
        rows = cursor.fetchall()
    tables: dict[str, dict[str, tuple[str, bool, bool]]] = {}
    for table, column, pg_type, not_null, has_default in rows:
        tables.setdefault(table, {})[column] = (pg_type, not_null, has_default)
    return tables


def test_blueprint_defines_the_tables_this_fr_must_build() -> None:
    names = set(blueprint_tables())
    assert OUTSIDE_SECTION_7 <= names
    assert SECTION_7_1 <= names
    assert len(names) == 47


def test_every_blueprint_table_exists() -> None:
    missing = set(blueprint_tables()) - set(_database_columns())
    assert not missing, sorted(missing)


@pytest.mark.parametrize("table", sorted(blueprint_tables()))
def test_columns_have_the_blueprint_names_types_and_nullability(table: str) -> None:
    actual = _database_columns()[table]
    expected = blueprint_tables()[table].columns
    extra = set(actual) - set(expected) - set(ADDED_COLUMNS.get(table, {}))
    assert not extra, f"{table}: columns not in the blueprint {sorted(extra)}"
    for name, column in expected.items():
        assert name in actual, f"{table}.{name} is missing"
        pg_type, not_null, has_default = actual[name]
        if name in ENCRYPTED.get(table, ()):
            assert (pg_type, not_null, has_default) == ("text", False, False)
            continue
        assert pg_type == column.pg_type, f"{table}.{name}: {pg_type}"
        assert not_null == column.not_null, f"{table}.{name}: NOT NULL {not_null}"
        assert has_default == column.has_default, f"{table}.{name}: DEFAULT"


@pytest.mark.parametrize("table", sorted(ADDED_COLUMNS))
def test_columns_added_in_section_7_1(table: str) -> None:
    actual = _database_columns()[table]
    for name, pg_type in ADDED_COLUMNS[table].items():
        assert name in actual, f"{table}.{name} is missing"
        assert actual[name][0] == pg_type
        assert actual[name][1] is False  # optional: filled by FR-071, FR-073, FR-074


def test_primary_keys_are_the_blueprint_ones() -> None:
    sql = """
        SELECT c.relname, array_agg(a.attname ORDER BY k.ord)
        FROM pg_constraint p
        JOIN pg_class c ON c.oid = p.conrelid
        CROSS JOIN LATERAL unnest(p.conkey) WITH ORDINALITY AS k(attnum, ord)
        JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum = k.attnum
        WHERE p.contype = 'p'
        GROUP BY c.relname
    """
    with connection.cursor() as cursor:
        cursor.execute(sql)
        keys = {table: tuple(cols) for table, cols in cursor.fetchall()}
    for name, table in blueprint_tables().items():
        assert keys.get(name) == table.primary_key, name


def test_blueprint_indexes_exist() -> None:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT tablename, indexdef FROM pg_indexes WHERE schemaname = 'public'"
        )
        defs = [(t, d) for t, d in cursor.fetchall()]
    tender = [d for t, d in defs if t == "tender"]
    assert any("(closing_at) WHERE (status = 'OPEN'" in d for d in tender)
    assert any("(tender_ref_normalised)" in d for d in tender)
    llm = [d for t, d in defs if t == "llm_task"]
    assert any("(status, priority, resume_after)" in d for d in llm)


def test_timestamps_are_stored_in_utc() -> None:
    with connection.cursor() as cursor:
        cursor.execute("SHOW TIMEZONE")
        assert cursor.fetchone() == ("UTC",)
