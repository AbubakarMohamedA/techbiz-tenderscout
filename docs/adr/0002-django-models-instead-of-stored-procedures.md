# ADR 0002: Django models and migrations instead of stored procedures

- Status: Accepted
- Date: 2026-12-15 (FR-001)

## Context

The K09 kit reached the database only through stored procedures, called with bound parameters from
one helper module, with SQL migrations, database roles and pgTAP tests. This suits a public API with a
separate DBA. TenderScout is an internal tool with many tables (blueprint §7) built by a small team,
and the blueprint names Django's admin as the first user interface.

## Decision

All data access goes through Django models in `src/tenderscout/db/`, with the table, column and
constraint names of blueprint §7, and schema changes are Django migrations. SQL is never built from
strings: where raw SQL is unavoidable it uses bound parameters. The stored-procedure layer, its SQL
folders and its tools are removed (ADR 0001).

## Consequences

- One source of truth for the schema; the admin, forms and tests work on the models directly.
- Semgrep (`ts-sql-string-building`, `ts-cursor-outside-migrations`) and the config guards refuse
  string-built SQL, `.raw()`, `.extra()`, `RawSQL` and direct cursors outside migrations.
- Database-level privileges (EXECUTE-only login) are no longer the guard against injection; the ORM
  and the scans are.
