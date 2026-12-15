# ADR 0003: Two settings layers checked at start-up; SQLite only in dev and tests until FR-002

- Status: Accepted; point 5 replaced by ADR 0006 (FR-002)
- Date: 2026-12-15 (FR-001)

## Context

Blueprint §18.3 puts deployment values in environment variables (Appendix B) and business tuning in
`config/*.yaml` (Appendix C, §9.7, §18.3). Some kit web settings have no name in Appendix B. FR-001
comes before FR-002, which brings PostgreSQL with pgvector, but the admin and sessions already need a
database. Tests must not use live services.

## Decision

1. Environment variables become one frozen `EnvSettings` (`common.env`), the YAML files frozen
   pydantic models (`common.app_config`). Both load before Django starts. Every problem is collected
   and reported at once, by variable or file name, never by value.
2. Kit web settings without an Appendix B name use the prefix `TENDERSCOUT_` (`SECRET_KEY`,
   `ALLOWED_HOSTS`, `TLS_MODE`, `NUM_PROXIES`, `LOG_LEVEL`, rate limits, `DB_CONN_MAX_AGE`,
   `CONFIG_DIR`, and the Gunicorn settings).
3. Any secret can be given as `<NAME>_FILE` (a mounted file); giving both is refused. The shipped env
   files hold no secret values, only `_FILE` paths (checked by `tools/check-config-guards.sh`).
4. `APP_ENV` is `dev`, `staging` or `production`. Staging and production refuse SQLite, `TLS_MODE=off`,
   `ALLOWED_HOSTS=*`, a missing or weak secret key and a missing Redis.
5. Until FR-002, `dev.env` uses SQLite (`build/dev.sqlite3`) and tests an in-memory SQLite database.
   Without `REDIS_URL` the cache is local memory (one process).
6. The Django secret key must meet Django's own rule (50+ characters, 5+ different, no
   `django-insecure-` prefix); in dev a random key is made per process if none is given.

## Consequences

- A wrong deployment setting stops start-up with a message that names it, and cannot leak a secret.
- Database-specific behaviour (pgvector, PostgreSQL constraints) is not tested until FR-002 switches
  dev and tests to PostgreSQL in a container.
