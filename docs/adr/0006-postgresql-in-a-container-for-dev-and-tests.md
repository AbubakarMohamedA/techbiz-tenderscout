# ADR 0006: PostgreSQL 16 with pgvector in a local container for dev and tests

- Status: Accepted (replaces point 5 of ADR 0003)
- Date: 2026-12-15 (FR-002)

## Context

The schema of blueprint §7 needs PostgreSQL: `vector(n)` columns (pgvector), `text[]` arrays, `jsonb`,
partial unique indexes and `num_nonnulls()` checks. SQLite cannot hold it, and constraints must be
tested where they run (§5: PostgreSQL 16 + pgvector). The build machine has podman but no Docker or
podman-compose, and ports 5432 and 5433 belong to other databases. Tests must not use live services,
and database tests must never be skipped silently.

## Decision

1. One container, `tenderscout-pg`, from `docker.io/pgvector/pgvector:pg16`, on `127.0.0.1:5442`
   only, user and database `tenderscout`, **trust authentication**: no password exists, so none can
   leak into Git. This is for a developer machine and CI only; servers use a password through
   `DATABASE_URL_FILE` (ADR 0003).
2. `tools/dev-db.sh start|stop|rm|status` manages it. `start` does nothing if something already
   answers on the port (a Compose container, or the CI service), otherwise starts or creates the
   container and waits until the server accepts TCP connections. `make check` runs it before pytest;
   `make db` runs it alone.
3. `docker/compose.dev.yml` describes the same service for people who have Compose.
4. `config.settings.test` and `dev.env` use `postgresql://tenderscout@127.0.0.1:5442/tenderscout`;
   `TEST_DATABASE_URL` points the tests elsewhere. pytest-django creates and drops its own `test_`
   database.
5. When the database does not answer, the root `conftest.py` stops pytest at once with one line:
   where it looked and `tools/dev-db.sh start`. Nothing is skipped.
6. CI runs the same image, pinned by digest, as a service container on the same port.

## Consequences

- Every test runs against the real database engine and extension, including the migrations to zero
  and back.
- `make check` needs podman, Compose or an already running database. Without one, it fails with
  the command to run.
- SQLite URLs still parse in dev (ADR 0003), but `migrate` needs PostgreSQL from FR-002 on.
