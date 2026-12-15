#!/usr/bin/env bash
# tools/smoke.sh: start the service locally (Django's development server, dev settings) and exercise
# the example feature end to end over HTTP (KIT-CONVENTIONS §6 step 6): health, IdP tokens, the list
# with paging and Kiswahili, Problem Details, request IDs, security headers, rate-limit headers and log
# redaction. Leaves nothing running.
#
#   tools/smoke.sh          memory driver (synthetic data, no database)
#   tools/smoke.sh --sql    stored procedures on PostgreSQL, in a throwaway database built and dropped
#                           here (tools/lib-throwaway-db.sh; needs a local PostgreSQL superuser
#                           connection, or the CI postgres service)
# Tokens come from tools/dev_idp.py (the dev stand-in for the government IdP).
# D-12: Module name smoke.sh | change list in CHANGELOG.md
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck source=tools/lib-throwaway-db.sh
. tools/lib-throwaway-db.sh

py=${PYTHON:-.venv/bin/python}
mode=memory
[ "${1:-}" = "--sql" ] && mode=sql
port=${SMOKE_PORT:-8765}
base="http://127.0.0.1:$port"
work=build/smoke
rm -rf "$work"; mkdir -p "$work"

token() { "$py" tools/dev_idp.py "$@"; }
tok1=$(token citizen-demo-001) # also creates .dev-idp/ keys before the service reads them
tok2=$(token citizen-demo-002)
tok_other=$(token citizen-demo-001 --scope reports:read)

server=""
stop() {
  [ -n "$server" ] && { kill "$server" 2>/dev/null || true; wait "$server" 2>/dev/null || true; }
  throwaway_db_drop
}
trap stop EXIT

extra=(CITIZEN_API_DATA_DRIVER="$mode" CITIZEN_API_LOG_LEVEL=INFO)
if [ "$mode" = sql ]; then
  throwaway_db_create kit_test_smoke
  extra+=(CITIZEN_API_DB_HOST=127.0.0.1 CITIZEN_API_DB_PORT="${PGPORT:-5432}" CITIZEN_API_DB_NAME="$TDB_NAME"
          CITIZEN_API_DB_USER="$TDB_APP" CITIZEN_API_DB_PASSWORD_FILE="$TDB_PASSWORD_FILE"
          CITIZEN_API_DB_SSL_MODE=disable)
fi
# Build the Kiswahili catalogue the way verify.sh and the release do (Django's compilemessages, GNU
# gettext; the .mo is not committed, ADR 0003 item 5); SMK-10 and SMK-13 read it.
pyexe=$("$py" -c 'import sys; print(sys.executable)')
(cd src && env -u DJANGO_SETTINGS_MODULE "$pyexe" -m django compilemessages >/dev/null)
env "${extra[@]}" DJANGO_SETTINGS_MODULE=config.settings.dev \
  "$py" src/manage.py runserver "127.0.0.1:$port" --noreload >"$work/app.log" 2>&1 &
server=$!
echo "Smoke ($mode driver): service started (PID $server; stopped on exit)"
for _ in $(seq 1 50); do curl -fsS -o /dev/null "$base/health/live" 2>/dev/null && break; sleep 0.2; done

passed=0
check() { # $1 description, $2 condition result (0 = pass)
  if [ "$2" -eq 0 ]; then passed=$((passed + 1)); echo "ok   $1"; else echo "FAIL $1"; exit 1; fi
}
get() { # $1 name, $2 path, rest: curl options -> writes $work/$1.{h,b}, prints status
  local name=$1 path=$2; shift 2
  curl -sS -o "$work/$name.b" -D "$work/$name.h" -w '%{http_code}' "$@" "$base$path"
}
header() { grep -i "^$2:" "$work/$1.h" | head -n1 | cut -d' ' -f2- | tr -d '\r'; }
json() { # $1 name, $2 dotted path -> value (lists print their length, null prints null)
  "$py" -c 'import json, sys
v = json.load(open(sys.argv[1], encoding="utf-8"))
for k in sys.argv[2].split("."):
    v = v.get(k) if isinstance(v, dict) else None
print(len(v) if isinstance(v, list) else ("null" if v is None else v), end="")' "$work/$1.b" "$2"
}

s=$(get live /health/live);              check "SMK-01 /health/live is 200" "$([ "$s" = 200 ]; echo $?)"
s=$(get ready /health/ready);            check "SMK-02 /health/ready is 200 ($mode driver ready)" "$([ "$s" = 200 ]; echo $?)"
check "SMK-03 X-Request-ID on every response" "$([ -n "$(header live X-Request-ID)" ]; echo $?)"
check "SMK-04 nosniff, no-store, CSP, frame denial, no X-Powered-By" \
  "$([ "$(header live X-Content-Type-Options)" = nosniff ] && [ "$(header live Cache-Control)" = no-store ] \
     && [ -n "$(header live Content-Security-Policy)" ] && [ "$(header live X-Frame-Options)" = DENY ] \
     && ! grep -qi '^X-Powered-By' "$work/live.h"; echo $?)"

s=$(get anon /api/v1/applications)
check "SMK-05 no token is 401 Problem Details with WWW-Authenticate" \
  "$([ "$s" = 401 ] && [[ "$(header anon Content-Type)" == application/problem+json* ]] && [ "$(json anon code)" = AUTH_REQUIRED ] && [[ "$(header anon WWW-Authenticate)" == Bearer* ]]; echo $?)"
check "SMK-06 problem requestId equals the X-Request-ID header" "$([ "$(json anon requestId)" = "$(header anon X-Request-ID)" ]; echo $?)"

rid=6f1c9a52-3b0e-4b8e-9a63-2d1f0c7e4b11
s=$(get list /api/v1/applications -H "Authorization: Bearer $tok1" -H "X-Request-ID: $rid")
check "SMK-07 signed-in list is 200 with 3 applications" "$([ "$s" = 200 ] && [ "$(json list data)" = 3 ]; echo $?)"
check "SMK-08 caller's X-Request-ID is echoed in header and metadata" \
  "$([ "$(header list X-Request-ID)" = "$rid" ] && [ "$(json list metadata.requestId)" = "$rid" ]; echo $?)"
check "SMK-09 English by default (Content-Language: en)" "$([ "$(header list Content-Language)" = en ]; echo $?)"

s=$(get sw /api/v1/applications -H "Authorization: Bearer $tok1" -H 'Accept-Language: sw')
check "SMK-10 Kiswahili service names with Accept-Language: sw" \
  "$([ "$s" = 200 ] && [ "$(header sw Content-Language)" = sw ] && grep -q 'Kibali cha' "$work/sw.b"; echo $?)"

s=$(get p1 '/api/v1/applications?limit=2' -H "Authorization: Bearer $tok1")
cursor=$(json p1 page.nextCursor)
s2=$(get p2 "/api/v1/applications?limit=2&cursor=$cursor" -H "Authorization: Bearer $tok1")
check "SMK-11 cursor paging: 2 then 1, last page has no cursor" \
  "$([ "$s" = 200 ] && [ "$cursor" != null ] && [ "$s2" = 200 ] && [ "$(json p2 data)" = 1 ] && [ "$(json p2 page.nextCursor)" = null ]; echo $?)"

s=$(get mine /api/v1/applications -H "Authorization: Bearer $tok2")
check "SMK-12 another citizen sees only their own (none)" "$([ "$s" = 200 ] && [ "$(json mine data)" = 0 ]; echo $?)"

s=$(get bad '/api/v1/applications?limit=101' -H "Authorization: Bearer $tok1" -H 'Accept-Language: sw')
check "SMK-13 limit 101 is 422 VALIDATION_ERROR naming the field, title in Kiswahili" \
  "$([ "$s" = 422 ] && [ "$(json bad code)" = VALIDATION_ERROR ] && grep -q '"field":"limit"' "$work/bad.b" && grep -q 'Baadhi' "$work/bad.b"; echo $?)"

s=$(get scope /api/v1/applications -H "Authorization: Bearer $tok_other")
check "SMK-14 token without applications:read is 403 ACCESS_DENIED" "$([ "$s" = 403 ] && [ "$(json scope code)" = ACCESS_DENIED ]; echo $?)"

forged="${tok1%.*}.$(printf 'A%.0s' $(seq 1 86))"
s=$(get forged /api/v1/applications -H "Authorization: Bearer $forged")
check "SMK-15 token with a forged signature is 401" "$([ "$s" = 401 ]; echo $?)"

s=$(get missing /api/v1/nothing-here -H "Authorization: Bearer $tok1")
check "SMK-16 unknown route is 404 Problem Details" "$([ "$s" = 404 ] && [ "$(json missing code)" = RESOURCE_NOT_FOUND ]; echo $?)"

check "SMK-17 log lines are JSON with requestId and no token or query string" \
  "$(grep '^{' "$work/app.log" | "$py" -c 'import json, sys
[json.loads(line) for line in sys.stdin]' \
     && grep -q '"requestId":"'"$rid"'"' "$work/app.log" && ! grep -qF "${tok1##*.}" "$work/app.log" \
     && ! grep -qi 'bearer ey' "$work/app.log" && ! grep -q 'limit=2' "$work/app.log"; echo $?)"

check "SMK-18 per-user rate-limit headers (100 per minute)" "$([ "$(header list X-RateLimit-Limit)" = 100 ]; echo $?)"

echo "Smoke ($mode driver): $passed checks passed."
