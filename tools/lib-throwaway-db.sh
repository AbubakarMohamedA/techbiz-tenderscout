#!/usr/bin/env bash
# tools/lib-throwaway-db.sh: sourced by tools/test-int.sh and tools/smoke.sh --sql. Builds a throwaway
# PostgreSQL database with its own owner and service logins (db/setup/roles.sql), applies the
# migrations and the synthetic seed, and gives the service login a random one-off password written to a
# 0600 file under build/ (never printed, never on a command line). throwaway_db_drop removes it all.
# Needs a local PostgreSQL superuser connection, or the postgres:16 service container in CI (P3 §6.3).
# Taken from the Project-Kits NestJS kit (K08) with Python instead of Node for the random password.
# D-12: Module name lib-throwaway-db.sh | change list in CHANGELOG.md

# Sets TDB_NAME, TDB_APP, TDB_OWNER, TDB_PASSWORD_FILE. $1: name prefix (letters and _ only).
throwaway_db_create() {
  command -v psql >/dev/null || { echo "psql not found: install the PostgreSQL client"; return 2; }
  local suffix; suffix="$(date +%s)_$$"
  TDB_NAME="${1}_${suffix}"
  TDB_OWNER="kit_owner_${suffix}"
  TDB_APP="kit_app_${suffix}"
  TDB_DIR="build/secret-${suffix}"
  TDB_PASSWORD_FILE="$TDB_DIR/password"

  createdb "$TDB_NAME"
  psql -X -q -v ON_ERROR_STOP=1 -d "$TDB_NAME" -v "app_role=$TDB_APP" -v "owner_role=$TDB_OWNER" -f db/setup/roles.sql
  psql -X -q -v ON_ERROR_STOP=1 -d "$TDB_NAME" -c "GRANT CREATE ON DATABASE \"$TDB_NAME\" TO \"$TDB_OWNER\""
  PGDATABASE="$TDB_NAME" APP_ROLE="$TDB_APP" MIGRATE_AS_ROLE="$TDB_OWNER" tools/db-migrate.sh
  psql -X -q -v ON_ERROR_STOP=1 -d "$TDB_NAME" -f db/seed/dev_applications.sql

  mkdir -p "$TDB_DIR"
  chmod 700 "$TDB_DIR"
  (umask 077 && "${PYTHON:-.venv/bin/python}" -c 'import secrets, sys; sys.stdout.write(secrets.token_hex(24))' > "$TDB_PASSWORD_FILE")
  # The password reaches psql on standard input only.
  { printf "ALTER ROLE \"%s\" PASSWORD '" "$TDB_APP"; cat "$TDB_PASSWORD_FILE"; printf "';\n"; } \
    | psql -X -q -v ON_ERROR_STOP=1 -d "$TDB_NAME"
}

throwaway_db_drop() {
  [ -n "${TDB_DIR:-}" ] && rm -rf "$TDB_DIR"
  [ -n "${TDB_NAME:-}" ] && dropdb --if-exists "$TDB_NAME" >/dev/null 2>&1
  [ -n "${TDB_APP:-}" ] && psql -X -q -d postgres -c "DROP ROLE IF EXISTS \"$TDB_APP\"" \
    -c "DROP ROLE IF EXISTS \"$TDB_OWNER\"" >/dev/null 2>&1
  return 0
}
