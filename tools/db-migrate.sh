#!/usr/bin/env bash
# tools/db-migrate.sh: apply db/migrations/V*.sql once each, in order, then every changed repeatable
# R__*.sql (db/functions, db/procedures, db/triggers), recording checksums in meta.schema_history
# (P3 §6.2: versioned, reviewed migrations; 3D §4.4). Applied files must never change: a changed V file fails.
# D-12: Module name db-migrate.sh | change list in CHANGELOG.md
#
# Connection: the standard libpq variables (PGHOST, PGPORT, PGDATABASE, PGUSER, PGSSLMODE ...).
#   The password comes from PGPASSWORD or ~/.pgpass set by the pipeline from its secrets store, never a file in the repo.
# Required:  APP_ROLE        the service login that receives EXECUTE (e.g. citizen_api_app)
# Optional:  MIGRATE_AS_ROLE run "SET ROLE" to this owner role first, so objects are owned by it
set -euo pipefail
cd "$(dirname "$0")/.."

: "${APP_ROLE:?APP_ROLE is required (the service login, e.g. citizen_api_app)}"
name_re='^[a-z_][a-z0-9_]{0,62}$'
[[ "$APP_ROLE" =~ $name_re ]] || { echo "APP_ROLE is not a plain role name"; exit 2; }
[[ -z "${MIGRATE_AS_ROLE:-}" || "$MIGRATE_AS_ROLE" =~ $name_re ]] || { echo "MIGRATE_AS_ROLE is not a plain role name"; exit 2; }

# TLS only for anything that is not this machine (S3-SEC-26).
case "${PGHOST:-}" in
  ''|/*|localhost|127.0.0.1|::1) ;;
  *) [ "${PGSSLMODE:-}" = "verify-full" ] || { echo "PGSSLMODE=verify-full is required for remote hosts"; exit 2; } ;;
esac

set_role=()
[ -n "${MIGRATE_AS_ROLE:-}" ] && set_role=(-c "SET ROLE \"$MIGRATE_AS_ROLE\"")
psql_base=(psql -X -q -v ON_ERROR_STOP=1 -v "app_role=$APP_ROLE")

"${psql_base[@]}" "${set_role[@]}" -c "
  CREATE SCHEMA IF NOT EXISTS meta;
  REVOKE ALL ON SCHEMA meta FROM PUBLIC;
  CREATE TABLE IF NOT EXISTS meta.schema_history (
      script     varchar(200) PRIMARY KEY,
      checksum   char(64)     NOT NULL,
      applied_at timestamptz  NOT NULL DEFAULT now(),
      applied_by varchar(64)  NOT NULL DEFAULT current_user
  );"

recorded() { # $1 script name (validated) -> checksum or empty
  "${psql_base[@]}" -tA -c "SELECT checksum FROM meta.schema_history WHERE script = '$1'"
}

apply() { # $1 file, $2 script name, $3 checksum
  "${psql_base[@]}" --single-transaction "${set_role[@]}" -f "$1" -c "
    INSERT INTO meta.schema_history (script, checksum) VALUES ('$2', '$3')
    ON CONFLICT (script) DO UPDATE SET checksum = EXCLUDED.checksum, applied_at = now(), applied_by = current_user;"
  echo "applied $2"
}

file_re='^(V[0-9]{4}__|R__)[a-z0-9_]+\.sql$'
for f in db/migrations/V*.sql db/functions/R__*.sql db/procedures/R__*.sql db/triggers/R__*.sql; do
  [ -e "$f" ] || continue
  script=$(basename "$f")
  [[ "$script" =~ $file_re ]] || { echo "Bad migration file name: $f"; exit 2; }
  sum=$(sha256sum "$f" | cut -d' ' -f1)
  old=$(recorded "$script")
  if [ -z "$old" ]; then
    apply "$f" "$script" "$sum"
  elif [ "$old" != "$sum" ]; then
    case "$script" in
      V*) echo "Applied migration changed: $script (add a new V file instead)"; exit 1 ;;
      *)  apply "$f" "$script" "$sum" ;;
    esac
  fi
done
echo "Database migrations: OK"
