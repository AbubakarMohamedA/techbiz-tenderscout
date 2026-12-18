#!/usr/bin/env bash
# tools/check-deploy.sh: `manage.py check --deploy --fail-level WARNING` against the production
# settings for each deployed environment file. The secret files the settings need are generated
# here with random values in a 0700 folder under build/ and deleted afterwards; nothing secret is
# printed or kept. No database, cache or other service is contacted.
#   tools/check-deploy.sh                staging and production
#   tools/check-deploy.sh production     one environment
set -euo pipefail
cd "$(dirname "$0")/.."

py=.venv/bin/python  # not $PYTHON: CI and the Makefile use that for the interpreter that builds .venv
envs=("$@")
[ "${#envs[@]}" -eq 0 ] && envs=(staging production)

mkdir -p build
secrets_dir=$(mktemp -d build/deploy-check.XXXXXX)
chmod 700 "$secrets_dir"
trap 'rm -rf "$secrets_dir"' EXIT
token() { "$py" -c 'import secrets; print(secrets.token_urlsafe(64))'; }
secret_for() { # $1 key without _FILE -> a throwaway value of the right shape
  case "$1" in
    DATABASE_URL) echo "postgresql://tenderscout:$(token)@db.example.invalid:5432/tenderscout?sslmode=verify-full" ;;
    REDIS_URL) echo "rediss://:$(token)@redis.example.invalid:6379/0" ;;
    DATA_ENCRYPTION_KEY) openssl rand -base64 32 ;;
    *) token ;;
  esac
}

for e in "${envs[@]}"; do
  file="config/environments/$e.env"
  [ -f "$file" ] || { echo "no $file"; exit 2; }
  echo "== check --deploy ($e)"
  mapfile -t values < <(grep -E '^[A-Z][A-Z0-9_]*=' "$file" | grep -vE '_FILE=')
  files=()
  while IFS= read -r key; do
    (umask 077 && secret_for "$key" > "$secrets_dir/$key")
    files+=("${key}_FILE=$secrets_dir/$key")
  done < <(sed -n 's/^\([A-Z][A-Z0-9_]*\)_FILE=.*/\1/p' "$file")
  env -i PATH="$PATH" HOME="${HOME:-/tmp}" "${values[@]}" "${files[@]}" \
    "$py" src/manage.py check --deploy --fail-level WARNING
done
echo "Deployment check: OK (${envs[*]})"
