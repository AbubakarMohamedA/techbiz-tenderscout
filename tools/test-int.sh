#!/usr/bin/env bash
# tools/test-int.sh: integration tests against PostgreSQL (3D §4.11 "Integration", §5.3.6 "Database";
# IT-120..IT-126). Builds a throwaway database with throwaway owner and service logins, applies the
# migrations and the synthetic seed (tools/lib-throwaway-db.sh), runs `pytest -m integration` as the
# EXECUTE-only service login, then drops everything. Needs a local PostgreSQL superuser connection, or
# the postgres:16 service container in CI.
# D-12: Module name test-int.sh | change list in CHANGELOG.md
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck source=tools/lib-throwaway-db.sh
. tools/lib-throwaway-db.sh

trap throwaway_db_drop EXIT
throwaway_db_create kit_test_int

CITIZEN_API_DATA_DRIVER=sql \
CITIZEN_API_DB_HOST="${PGHOST:-127.0.0.1}" \
CITIZEN_API_DB_PORT="${PGPORT:-5432}" \
CITIZEN_API_DB_NAME="$TDB_NAME" \
CITIZEN_API_DB_USER="$TDB_APP" \
CITIZEN_API_DB_PASSWORD_FILE="$TDB_PASSWORD_FILE" \
CITIZEN_API_DB_SSL_MODE=disable \
  "${PYTHON:-.venv/bin/python}" -m pytest -p no:cacheprovider -q -m integration tests/integration
echo "Integration tests: OK"
