#!/usr/bin/env bash
# D-12: Module name build-release.sh | change list in CHANGELOG.md
# tools/build-release.sh: build the release (runtime-only) environment and, with --check, start it
# the way production does and probe it (3D §5.3.10 "Build, signing and release", §6 step 6; KIT-CONVENTIONS §6
# "release build"). Signing, the SBOM and provenance are CI jobs on tags (.github/workflows/ci.yml,
# S3-SSC-01, S3-SSC-05); nothing here signs or publishes anything.
#   tools/build-release.sh           fresh venv in build/release/ from the hashed requirements.txt
#   tools/build-release.sh --check   also run REL-01..REL-11 below
# REL-01 install from requirements.txt with --require-hashes (runtime pins only)
# REL-02 build the Kiswahili catalogue (django-admin compilemessages, GNU gettext) and byte-compile src/
# REL-03 no development tool (pytest, ruff, mypy, pip-audit) is importable in the release venv
# REL-04 gunicorn with prod.env and TLS_MODE=service answers GET /health/live 200 over TLS 1.2+
# REL-05 /health/ready fails closed (503 "fail") when the database is unreachable
# REL-06 /api/v1/applications fails closed (503 problem+json) when the rate-limit cache is down;
#        security headers (HSTS, CSP, nosniff, no-store, Server: mcda-api) are present
# REL-07 plain HTTP to the TLS port is refused
# REL-08 an unsafe shared setting (database TLS off) stops start-up
# REL-09 no secret value appears in the server log
# REL-10 stopping the recorded PID stops Gunicorn: nothing answers on the port afterwards
# REL-11 with Accept-Language: sw the release answers a 404 in Kiswahili (catalogue built by compilemessages)
# The database and cache addresses point at a closed local port so no outside connection is made;
# the certificate is a throwaway self-signed one for api.example.go.ke. Secrets are random files in
# build/ and are deleted on exit.
set -euo pipefail
cd "$(dirname "$0")/.."

PY_BASE="${PYTHON_BASE:-python3}"
OUT=build/release
mkdir -p build
rm -rf "$OUT"
"$PY_BASE" -c 'import sys; sys.exit(sys.version_info < (3, 14))' \
  || { echo "$PY_BASE is not Python 3.14+ (.python-version): set PYTHON_BASE=python3.14"; exit 1; }
"$PY_BASE" -m venv "$OUT/venv"
REL_PY="$OUT/venv/bin/python"
"$REL_PY" -m pip install --quiet --disable-pip-version-check --require-hashes --no-deps \
  -r requirements.txt
echo "REL-01 ok: runtime installed from hashed lockfile"
command -v msgfmt >/dev/null || { echo "REL-02 FAIL: GNU gettext (msgfmt) is not installed"; exit 1; }
(cd src && env -u DJANGO_SETTINGS_MODULE "$PWD/../$REL_PY" -m django compilemessages >/dev/null)
for po in src/*/locale/*/LC_MESSAGES/django.po; do
  [ -s "${po%.po}.mo" ] || { echo "REL-02 FAIL: ${po%.po}.mo not built"; exit 1; }
done
"$REL_PY" -m compileall -q src >/dev/null
echo "REL-02 ok: Kiswahili catalogue compiled (django-admin compilemessages) and src byte-compiled"
for tool in pytest ruff mypy pip_audit; do
  if "$REL_PY" -c "import $tool" 2>/dev/null; then echo "REL-03 FAIL: $tool in release"; exit 1; fi
done
echo "REL-03 ok: no development tools in the release venv"

[ "${1:-}" = "--check" ] || { echo "Release build: OK ($OUT)"; exit 0; }

work=$(mktemp -d "$PWD/build/release-check.XXXXXX")
chmod 700 "$work"
pid=""
cleanup() { [ -n "$pid" ] && kill "$pid" 2>/dev/null || true; rm -rf "$work"; }
trap cleanup EXIT
for name in secret_key db_password cache_password; do
  (umask 077 && "$REL_PY" -c 'import secrets; print(secrets.token_urlsafe(48))' > "$work/$name")
done
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -days 1 \
  -subj "/CN=api.example.go.ke" -addext "subjectAltName=DNS:api.example.go.ke" \
  -keyout "$work/tls.key" -out "$work/tls.crt" 2>/dev/null
port=$("$REL_PY" -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')

# The process environment as an array, so `env -i` itself is backgrounded and execs Gunicorn: $! is
# then the Gunicorn master, and the EXIT trap stops it (a backgrounded shell function would leave $! as
# a subshell and orphan the master and its workers when killed).
mapfile -t prod_env < <(grep -E '^[A-Z][A-Z0-9_]*=' config/environments/prod.env | grep -vE '_FILE=')
run_env=(env -i PATH="$PATH" HOME="$work" "${prod_env[@]}"
  CITIZEN_API_SECRET_KEY_FILE="$work/secret_key"
  CITIZEN_API_DB_PASSWORD_FILE="$work/db_password"
  CITIZEN_API_CACHE_PASSWORD_FILE="$work/cache_password"
  CITIZEN_API_DB_HOST=127.0.0.1 CITIZEN_API_DB_PORT=9
  CITIZEN_API_DB_SSL_ROOT_CERT="$work/tls.crt"
  CITIZEN_API_CACHE_URL=rediss://127.0.0.1:9/0
  CITIZEN_API_TLS_MODE=service CITIZEN_API_NUM_PROXIES=0
  CITIZEN_API_TLS_CERT_FILE="$work/tls.crt" CITIZEN_API_TLS_KEY_FILE="$work/tls.key"
  CITIZEN_API_BIND="127.0.0.1:$port" CITIZEN_API_WORKERS=2)

"${run_env[@]}" "$OUT/venv/bin/gunicorn" -c gunicorn.conf.py > "$work/server.log" 2>&1 &
pid=$!
echo "Release check: Gunicorn started (PID $pid; stopped on exit)"
base="https://api.example.go.ke:$port"
curl_tls() {
  curl -s --max-time 15 --tlsv1.2 --cacert "$work/tls.crt" \
    --resolve "api.example.go.ke:$port:127.0.0.1" "$@"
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
[ "$status" = 503 ] && grep -q '"fail"' "$work/ready.json" || fail REL-05 "ready answered $status"
echo "REL-05 ok: /health/ready 503 fail with the database down"

status=$(curl_tls -D "$work/api.h" -o "$work/api.json" -w '%{http_code}' \
  -H 'Accept: application/json' "$base/api/v1/applications" || true)
[ "$status" = 503 ] || fail REL-06 "api answered $status"
for header in 'content-type: application/problem+json' 'strict-transport-security: max-age=31536000' \
  'content-security-policy:' 'x-content-type-options: nosniff' 'cache-control: no-store' \
  'server: mcda-api'; do
  grep -qi "^$header" "$work/api.h" || fail REL-06 "missing header $header"
done
echo "REL-06 ok: API fails closed (503 problem+json) with the cache down; security headers present"

# A path outside /api/ (no pre-auth limit, which answers before LocaleMiddleware) reaches handler404.
status=$(curl_tls -o "$work/nope-sw.json" -w '%{http_code}' -H 'Accept: application/json' \
  -H 'Accept-Language: sw' "$base/nope" || true)
if [ "$status" != 404 ] || ! grep -qF 'Ulichoomba hakikupatikana.' "$work/nope-sw.json"; then
  fail REL-11 "Kiswahili title missing (answered $status: $(cat "$work/nope-sw.json"))"
fi
echo "REL-11 ok: the release serves the Kiswahili catalogue built by compilemessages"

if curl -s --max-time 5 -o /dev/null "http://127.0.0.1:$port/health/live"; then
  fail REL-07 "plain HTTP answered"
fi
echo "REL-07 ok: plain HTTP refused"

if "${run_env[@]}" CITIZEN_API_DB_SSL_MODE=disable "$REL_PY" src/manage.py check >"$work/unsafe.log" 2>&1; then
  fail REL-08 "start-up accepted DB_SSL_MODE=disable"
fi
grep -q "SSL_MODE" "$work/unsafe.log" || fail REL-08 "refusal did not name the setting"
echo "REL-08 ok: unsafe setting refused at start-up"

kill "$pid" && wait "$pid" 2>/dev/null || true
pid=""
for name in secret_key db_password cache_password; do
  grep -qF "$(cat "$work/$name")" "$work/server.log" && fail REL-09 "$name in the log"
done
grep -q "BEGIN" "$work/server.log" && fail REL-09 "key material in the log"
echo "REL-09 ok: no secret in the server log"

if curl_tls --max-time 5 -o /dev/null "$base/health/live"; then
  fail REL-10 "the server still answers after its recorded PID was stopped"
fi
echo "REL-10 ok: stopping the recorded PID stops the server (nothing left running)"
echo "Release check: OK (REL-01..REL-11)"
