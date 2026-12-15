# ADR 0002: All data access through stored procedures behind repositories (D-18 "Data access")

- Status: Proposed (approve at Gate 0; **the DBA signs this ADR**, 3D §3.3 item 2)
- Date: yyyy-mm-dd (kit prepared 2026-12-10)
- Deciders: Head of ICT, DBA, Team Lead, Security lead

## Context

3D §3.3 item 2 asks every backend to record its data-access choice: either stored procedures for all data
access, called through repositories (3D §4.4), which **keeps Annex 9** (Std p.141); or ORM-generated SQL
with all of P3 §5's compensating controls. 3D §4.4 makes procedures the default in all three backend
frameworks (`S3-SEC-06`, `S3-ARC-13`). For Django, 3D §5.3.3 says: "Default: stored procedures through
the repository", called with the parameters passed separately and never formatted into the SQL string;
schema changes are SQL files in `db/migrations/` when this ADR keeps procedures.

A backend with no client code has no client-side logic to approve: D-17 is "Not applicable: API-only
backend" in the tracker (3D §3.3 item 3). That is why this kit's ADR 0002 is the data-access record.

## Decision

Stored procedures for **all** data access (3D §4.4 items 1–8), through Django's database connection and
psycopg 3, with **no Django models and no Django migrations**:

1. Business rules stay in the application tier (`src/applications/services/`,
   `src/applications/api/permissions.py`); data access is in PostgreSQL functions in `db/procedures/`,
   one file each, with the D-12 header (3D §4.1, §4.2).
2. Repositories (`src/applications/repositories.py`) call each function through
   `common.db.fetch_all()` with a declared `Procedure` (schema-qualified `usp_` name, column list and
   parameter count, all checked by pattern when the module loads). The SQL text is always
   `SELECT <columns> FROM <schema>.usp_<name>(%s, %s …) AS r(<columns>)`, with values passed as the
   parameter list and bound by the driver (`S3-SEC-06`).
   - **Why not `CALL` or `callproc` (the 3D §5.3.3 example):** psycopg 3 has no `callproc()`, and a
     PostgreSQL *procedure* cannot return a result set to `CALL`; read procedures are therefore
     set-returning **functions**, called with `SELECT … FROM`, the same method the Laravel and NestJS kits
     use. Write procedures may still be `CALL`ed through the same helper when the first one is added.
   - Enforced by Ruff `S608`, the Semgrep rules `kit-sql-string-building` and
     `kit-cursor-outside-db-helper`, `tools/check-config-guards.sh`, and the unit tests UT-080..UT-086
     and UT-140..UT-143.
3. Every call passes `SessionUserId` (the token subject) and `CorrelationId` (the request ID), and
   `BatchRunId` when a batch calls; the procedures refuse a call without them and write
   `audit.data_access` (`S3-PRV-11`), which is append-only (pgTAP UT-245, UT-246).
4. The service login `citizen_api_app` has `EXECUTE` on its own functions only and **no table rights**;
   the owner login `citizen_api_owner` is used only by the pipeline (`db/setup/roles.sql`; pgTAP
   UT-240..UT-247; integration test IT-123; `S3-SEC-23`). The connection uses `verify-full` TLS in every
   shared environment (`S3-SEC-26`, refused otherwise at start-up: REL-08), a 3-second connect timeout and
   a 5-second statement timeout (HC-001, HC-003), and its password is read from a mounted file
   (`CITIZEN_API_DB_PASSWORD_FILE`; `S3-SEC-27`).
5. Database failures become `MAINTENANCE` (SQLSTATE classes 08, 53, 57, or no SQLSTATE) and other
   database errors `SERVER_ERROR`; the SQLSTATE goes to the log only, never to the client (`S3-SEC-21`;
   UT-084..UT-086, IT-055, IT-126).
6. Optimistic concurrency (3D §4.4 item 5) is not exercised: the slice has no update. The first update
   procedure takes the row version and returns zero rows on conflict, mapped to `412` (`S3-API-11`), and
   runs inside `transaction.atomic()` with side effects in `transaction.on_commit()` (3D §5.3.3).
7. Migrations are reviewed SQL in `db/migrations/V*.sql`, applied once each by `tools/db-migrate.sh` with
   checksums in `meta.schema_history`; procedures are repeatable `R__*.sql` files (P3 §6.2). Django's
   `migrate` is not used; there are no models to migrate, and `django.contrib` apps that need tables
   (auth, sessions, admin) are not installed.
8. The `memory` driver (`InMemoryApplicationRepository`) serves the same synthetic rows for a first run
   without a database. `common/env.py` refuses it in test, UAT and production (UT-050).

The database layer (`db/`) is the same as the NestJS kit's (K08): one schema for all backend kits.

## Consequences

- The DBA reviews every change under `db/` and `src/common/db.py` (CODEOWNERS) and owns the procedure
  templates in `db/templates/`.
- Repository unit tests use a fake cursor; the integration tests (IT-120..IT-126, `tools/test-int.sh`)
  and `tools/smoke.sh --sql` run against PostgreSQL as the EXECUTE-only login, locally and in CI.
- A project that wants the Django ORM must replace this ADR with the deviation record and **all** of
  P3 §5's compensating controls (3D §5.3.3 "If the D-18 ORM deviation is approved"), signed by the DBA,
  and review every Django migration with `sqlmigrate`.
