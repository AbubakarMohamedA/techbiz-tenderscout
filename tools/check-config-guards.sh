#!/usr/bin/env bash
# tools/check-config-guards.sh: configuration and code guards (KIT-CONVENTIONS §5 items 5-7; 3D §4.6,
# §5.3.5; S3-SEC-20, S3-SEC-26, S3-SEC-27, S3-ARC-12). The full rule set is enforced at start-up by
# src/common/env.py (UT-040..UT-055 load every shipped file) and by `check --deploy`
# (tools/check-deploy.sh); this script adds the guards that are about the repository, not one process.
# D-12: Module name check-config-guards.sh | change list in CHANGELOG.md
set -euo pipefail
cd "$(dirname "$0")/.."

bad=0
fail() { echo "Config guard: $1"; bad=1; }
P=CITIZEN_API_
value() { # $1 file, $2 key without prefix -> value without quotes
  sed -n "s/^$P$2=//p" "$1" | tail -n 1 | tr -d '"'
}

envdir=config/environments
for e in dev test uat prod; do
  [ -f "$envdir/$e.env" ] || fail "missing $envdir/$e.env"
done

# Production hosts never appear in the other environments.
prod_db=$(value "$envdir/prod.env" DB_HOST)
prod_jwks_host=$(value "$envdir/prod.env" AUTH_JWKS_URL | sed -E 's#^https?://##; s#/.*##')
for e in dev test uat; do
  grep -qE "=${prod_db//./\\.}$" "$envdir/$e.env" && fail "$e.env names the production database $prod_db"
  grep -qE "//${prod_jwks_host//./\\.}/" "$envdir/$e.env" && fail "$e.env names the production IdP $prod_jwks_host"
done

# Shared environments: production settings, no fake backend, TLS everywhere, keys over https.
for e in test uat prod; do
  f="$envdir/$e.env"
  grep -qx 'DJANGO_SETTINGS_MODULE=config.settings.production' "$f" || fail "$e.env must use config.settings.production"
  [ "$(value "$f" ENV)" = "$e" ] || fail "$e.env must set ${P}ENV=$e"
  [ "$(value "$f" DATA_DRIVER)" = sql ] || fail "$e.env must use ${P}DATA_DRIVER=sql (no fake backend)"
  [ "$(value "$f" DB_SSL_MODE)" = verify-full ] || fail "$e.env must set ${P}DB_SSL_MODE=verify-full"
  [ "$(value "$f" TLS_MODE)" != off ] || fail "$e.env must not set ${P}TLS_MODE=off"
  [[ "$(value "$f" CACHE_URL)" == rediss://* ]] || fail "$e.env ${P}CACHE_URL must be rediss://"
  [[ "$(value "$f" AUTH_JWKS_URL)" == https://* ]] || fail "$e.env ${P}AUTH_JWKS_URL must be https"
  grep -q "^${P}AUTH_JWKS_FILE=" "$f" && fail "$e.env must not use ${P}AUTH_JWKS_FILE"
done

# No secret values in any settings file (S3-SEC-27): passwords and keys come from mounted files.
for f in "$envdir"/*.env; do
  grep -qE "^${P}(SECRET_KEY|DB_PASSWORD|CACHE_PASSWORD)=|^[A-Z_]*(PASSWORD|SECRET|TOKEN)=.+" "$f" \
    && fail "$f holds a secret value (use the *_FILE setting)"
done
for pattern in '.env' '.env.*' '/.dev-idp/' '/build/' '.venv/'; do
  grep -qxF -- "$pattern" .gitignore || fail ".gitignore must ignore $pattern"
done

# DEBUG is never switched on in settings (3D §5.3.5); settings are read only by common.env.
if grep -rnE '^\s*DEBUG\s*=\s*True' src/config; then fail "DEBUG = True in settings"; fi
if grep -rnE 'os\.environ|os\.getenv' src --include=*.py | grep -vE '^src/(common/env\.py|config/settings/|manage\.py|config/wsgi\.py)' \
     | grep -v '/tests/'; then
  fail "environment read outside common/env.py and the settings modules"
fi

# TLS verification is never switched off (KIT-CONVENTIONS §5 item 6; S3-SEC-26).
if grep -rnE "verify\s*=\s*False|CERT_NONE|check_hostname\s*=\s*False|_create_unverified_context" \
     --include=*.py src tools gunicorn.conf.py; then
  fail "TLS certificate verification is disabled"
fi

# Unsafe calls in application code (3D §5.3.3, §5.3.5; S3-SEC-08).
if grep -rnE "\b(eval|exec)\(|pickle\.loads?\(|yaml\.load\(|shell\s*=\s*True|os\.system\(|\.extra\(|RawSQL\(|mark_safe\(|csrf_exempt|AllowAny|CORS_ALLOW_ALL_ORIGINS" \
     src --include=*.py | grep -v '/tests/'; then
  fail "eval/exec, unsafe deserialisation, shell, raw SQL helpers, csrf_exempt, AllowAny or open CORS in application code"
fi

[ "$bad" -eq 0 ] && echo "Config guards: OK"
exit "$bad"
