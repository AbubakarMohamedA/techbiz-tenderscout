#!/usr/bin/env bash
# tools/test-db.sh: run the pgTAP tests (db/tests/*.sql) in a throwaway database with throwaway roles
# (3D §6: database unit tests; P3 §6.3). Needs a connection that may CREATEDB and CREATEROLE: a local
# PostgreSQL as its superuser, or the postgres:16 service container in CI. Leaves nothing behind.
# D-12: Module name test-db.sh | change list in CHANGELOG.md
set -euo pipefail
cd "$(dirname "$0")/.."

command -v psql >/dev/null || { echo "psql not found: install the PostgreSQL client"; exit 2; }
suffix="$(date +%s)_$$"
db="kit_test_${suffix}"
owner="kit_owner_${suffix}"
app="kit_app_${suffix}"

cleanup() {
  dropdb --if-exists "$db" >/dev/null 2>&1 || true
  psql -X -q -d postgres -c "DROP ROLE IF EXISTS \"$app\"" -c "DROP ROLE IF EXISTS \"$owner\"" >/dev/null 2>&1 || true
}
trap cleanup EXIT

createdb "$db"
psql -X -q -v ON_ERROR_STOP=1 -d "$db" -v "app_role=$app" -v "owner_role=$owner" -f db/setup/roles.sql
psql -X -q -v ON_ERROR_STOP=1 -d "$db" -c "GRANT CREATE ON DATABASE \"$db\" TO \"$owner\""

# pgTAP: the server extension if installed, otherwise the pinned SQL build (loaded into schema public).
if [ "$(psql -X -tA -d "$db" -c "SELECT count(*) FROM pg_available_extensions WHERE name = 'pgtap'")" = "1" ]; then
  psql -X -q -v ON_ERROR_STOP=1 -d "$db" -c "CREATE EXTENSION pgtap"
else
  tools/fetch-pgtap.sh
  psql -X -q -v ON_ERROR_STOP=1 -d "$db" -f .tools/pgtap/pgtap.sql >/dev/null
fi

PGDATABASE="$db" APP_ROLE="$app" MIGRATE_AS_ROLE="$owner" tools/db-migrate.sh

failed=0
for t in db/tests/test_*.sql; do
  echo "# $t"
  # finish(true) raises an error when any test fails, so psql exits non-zero.
  psql -X -q -v ON_ERROR_STOP=1 -d "$db" -v "app_role=$app" -v "owner_role=$owner" -P pager=off -tA -f "$t" || failed=1
done
[ "$failed" -eq 0 ] && echo "Database tests: OK"
exit "$failed"
