#!/usr/bin/env bash
# tools/build-release.sh: build the release (runtime-only) environment and, with --check, start it
# the way production does and probe it. Nothing here signs or publishes anything.
#   tools/build-release.sh           fresh venv in build/release/ from the hashed requirements.txt
#   tools/build-release.sh --check   also run REL-01..REL-10 below
# REL-01 install from requirements.txt with --require-hashes (runtime pins only)
# REL-02 byte-compile src/
# REL-03 no development tool (pytest, ruff, mypy, pip-audit) is importable in the release venv
# REL-04 gunicorn with production.env and TLS_MODE=service answers GET /health/live 200 over TLS 1.2+
# REL-05 /health/ready fails closed (503 "fail") when the database is unreachable
# REL-06 /admin/ fails closed (503 problem+json) when the rate-limit cache is down;
#        security headers (HSTS, CSP, nosniff, no-store, Server: tenderscout) are present
# REL-07 plain HTTP to the TLS port is refused
# REL-08 an unsafe deployed setting (ALLOWED_HOSTS=*) stops start-up, naming the setting
# REL-09 no secret value appears in the server log
# REL-10 stopping the recorded PID stops Gunicorn: nothing answers on the port afterwards
# The database and cache addresses point at a closed local port so no outside connection is made;
# the certificate is a throwaway self-signed one for tenderscout.example.invalid. Secrets are
# random files in build/ and are deleted on exit.
set -euo pipefail
cd "$(dirname "$0")/.."

PY_BASE="${PYTHON_BASE:-python3.14}"
OUT=build/release
mkdir -p build
rm -rf "$OUT"
"$PY_BASE" -c 'import sys; sys.exit(sys.version_info[:2] != (3, 14))' \
  || { echo "$PY_BASE is not Python 3.14: set PYTHON_BASE"; exit 1; }
"$PY_BASE" -m venv "$OUT/venv"
REL_PY="$OUT/venv/bin/python"
"$REL_PY" -m pip install --quiet --disable-pip-version-check --require-hashes --no-deps \
  -r requirements.txt
echo "REL-01 ok: runtime installed from hashed lockfile"
"$REL_PY" -m compileall -q src >/dev/null
echo "REL-02 ok: src byte-compiled"
for tool in pytest ruff mypy pip_audit; do
  if "$REL_PY" -c "import $tool" 2>/dev/null; then echo "REL-03 FAIL: $tool in release"; exit 1; fi
done
echo "REL-03 ok: no development tools in the release venv"

[ "${1:-}" = "--check" ] || { echo "Release build: OK ($OUT)"; exit 0; }

work=$(mktemp -d "$PWD/build/release-check.XXXXXX")
chmod 700 "$work"
pid=""
cleanup() {
  if [ -n "$pid" ]; then kill "$pid" 2>/dev/null || true; fi
  rm -rf "$work"
}
trap cleanup EXIT
token() { "$REL_PY" -c 'import secrets; print(secrets.token_urlsafe(48))'; }
(
  umask 077
  token > "$work/secret_key"
  token > "$work/llm_key"
  echo "postgresql://tenderscout:$(token)@127.0.0.1:9/tenderscout" > "$work/database_url"
  openssl rand -base64 32 > "$work/data_key"
  echo "rediss://:$(token)@127.0.0.1:9/0" > "$work/redis_url"
)
host=tenderscout.example.invalid
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -days 1 \
  -subj "/CN=$host" -addext "subjectAltName=DNS:$host" \
  -keyout "$work/tls.key" -out "$work/tls.crt" 2>/dev/null
port=$("$REL_PY" -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')

# The process environment as an array, so `env -i` itself is backgrounded and execs Gunicorn: $! is
# then the Gunicorn master, and the EXIT trap stops it.
mapfile -t prod_env < <(grep -E '^[A-Z][A-Z0-9_]*=' config/environments/production.env | grep -vE '_FILE=')
run_env=(env -i PATH="$PATH" HOME="$work" "${prod_env[@]}"
  TENDERSCOUT_ALLOWED_HOSTS="$host"
  TENDERSCOUT_SECRET_KEY_FILE="$work/secret_key"
  DATABASE_URL_FILE="$work/database_url"
  REDIS_URL_FILE="$work/redis_url"
  ANTHROPIC_API_KEY_FILE="$work/llm_key"
  DATA_ENCRYPTION_KEY_FILE="$work/data_key"
  TENDERSCOUT_TLS_MODE=service TENDERSCOUT_NUM_PROXIES=0
  TENDERSCOUT_TLS_CERT_FILE="$work/tls.crt" TENDERSCOUT_TLS_KEY_FILE="$work/tls.key"
  TENDERSCOUT_BIND="127.0.0.1:$port" TENDERSCOUT_WORKERS=2)

"${run_env[@]}" "$OUT/venv/bin/gunicorn" -c gunicorn.conf.py > "$work/server.log" 2>&1 &
pid=$!
echo "Release check: Gunicorn started (PID $pid; stopped on exit)"
base="https://$host:$port"
curl_tls() {
  curl -s --max-time 15 --tlsv1.2 --cacert "$work/tls.crt" \
    --resolve "$host:$port:127.0.0.1" "$@"
}
for _ in $(seq 1 50); do
  curl_tls -o /dev/null "$base/health/live" && break
  sleep 0.2
done

fail() { echo "$1 FAIL: $2"; echo "--- server log"; cat "$work/server.log"; exit 1; }
status=$(curl_tls -o "$work/live.json" -w '%{http_code}' "$base/health/live" || true)
[ "$status" = 200 ] || fail REL-04 "live answered $status"
echo "REL-04 ok: /health/live 200 over TLS"

status=$(curl_tls -o "$work/ready.json" -w '%{http_code}' "$base/health/ready" || true)
if [ "$status" != 503 ] || ! grep -q '"fail"' "$work/ready.json"; then
  fail REL-05 "ready answered $status"
fi
echo "REL-05 ok: /health/ready 503 fail with the database down"

status=$(curl_tls -D "$work/admin.h" -o "$work/admin.json" -w '%{http_code}' "$base/admin/login/" || true)
[ "$status" = 503 ] || fail REL-06 "admin answered $status"
for header in 'content-type: application/problem+json' 'strict-transport-security: max-age=31536000' \
  'content-security-policy:' 'x-content-type-options: nosniff' 'cache-control: no-store' \
  'server: tenderscout'; do
  grep -qi "^$header" "$work/admin.h" || fail REL-06 "missing header $header"
done
echo "REL-06 ok: admin fails closed (503 problem+json) with the cache down; security headers present"

if curl -s --max-time 5 -o /dev/null "http://127.0.0.1:$port/health/live"; then
  fail REL-07 "plain HTTP answered"
fi
echo "REL-07 ok: plain HTTP refused"

if "${run_env[@]}" TENDERSCOUT_ALLOWED_HOSTS='*' "$REL_PY" src/manage.py check >"$work/unsafe.log" 2>&1; then
  fail REL-08 "start-up accepted ALLOWED_HOSTS=*"
fi
grep -q "TENDERSCOUT_ALLOWED_HOSTS" "$work/unsafe.log" || fail REL-08 "refusal did not name the setting"
echo "REL-08 ok: unsafe setting refused at start-up"

kill "$pid"
wait "$pid" 2>/dev/null || true
pid=""
for name in secret_key llm_key data_key database_url redis_url; do
  grep -qF -- "$(cat "$work/$name")" "$work/server.log" && fail REL-09 "$name in the log"
done
grep -q "BEGIN" "$work/server.log" && fail REL-09 "key material in the log"
echo "REL-09 ok: no secret in the server log"

if curl_tls --max-time 5 -o /dev/null "$base/health/live"; then
  fail REL-10 "the server still answers after its recorded PID was stopped"
fi
echo "REL-10 ok: stopping the recorded PID stops the server (nothing left running)"
echo "Release check: OK (REL-01..REL-10)"
