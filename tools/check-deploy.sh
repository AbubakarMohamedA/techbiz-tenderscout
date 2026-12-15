#!/usr/bin/env bash
# tools/check-deploy.sh: `manage.py check --deploy --fail-level WARNING` against the production
# settings for each shared environment file (3D §5.3.5 "Deployment check", §5.3.6, §6 step 3;
# S3-SEC-20). The secret files the settings need are generated here with random values in a 0700
# folder under build/ and deleted afterwards; nothing secret is printed or kept. No database or cache
# connection is made.
#   tools/check-deploy.sh            test, uat and prod
#   tools/check-deploy.sh prod       one environment
# D-12: Module name check-deploy.sh | change list in CHANGELOG.md
set -euo pipefail
cd "$(dirname "$0")/.."

py=${PYTHON:-.venv/bin/python}
envs=("$@")
[ "${#envs[@]}" -eq 0 ] && envs=(test uat prod)

secrets_dir=$(mktemp -d build/deploy-check.XXXXXX 2>/dev/null || { mkdir -p build; mktemp -d build/deploy-check.XXXXXX; })
chmod 700 "$secrets_dir"
trap 'rm -rf "$secrets_dir"' EXIT
for name in secret_key db_password cache_password; do
  (umask 077 && "$py" -c 'import secrets; print(secrets.token_urlsafe(64))' > "$secrets_dir/$name")
done

for e in "${envs[@]}"; do
  file="config/environments/$e.env"
  [ -f "$file" ] || { echo "no $file"; exit 2; }
  echo "== check --deploy ($e)"
  env -i PATH="$PATH" HOME="${HOME:-/tmp}" \
    $(grep -E '^[A-Z][A-Z0-9_]*=' "$file" | grep -vE '_FILE=' | tr '\n' ' ') \
    CITIZEN_API_SECRET_KEY_FILE="$secrets_dir/secret_key" \
    CITIZEN_API_DB_PASSWORD_FILE="$secrets_dir/db_password" \
    CITIZEN_API_CACHE_PASSWORD_FILE="$secrets_dir/cache_password" \
    "$py" src/manage.py check --deploy --fail-level WARNING
done
echo "Deployment check: OK (${envs[*]})"
