#!/usr/bin/env bash
# tools/check-config-guards.sh: repository-wide configuration and code guards. The full rule set
# for one process is enforced at start-up by src/common/env.py (tests/settings load every shipped
# file) and by `check --deploy` (tools/check-deploy.sh); this script adds the guards that are about
# the repository as a whole.
set -euo pipefail
cd "$(dirname "$0")/.."

bad=0
fail() { echo "Config guard: $1"; bad=1; }
value() { # $1 file, $2 key -> last value, without quotes
  sed -n "s/^$2=//p" "$1" | tail -n 1 | tr -d '"'
}

envdir=config/environments
for e in dev staging production; do
  [ -f "$envdir/$e.env" ] || fail "missing $envdir/$e.env"
done
for f in keywords methods settings; do
  [ -f "config/$f.yaml" ] || fail "missing config/$f.yaml"
done
[ -f .env.example ] || fail "missing .env.example"

# Production hosts never appear in the dev or staging files.
IFS=, read -r -a prod_hosts <<< "$(value "$envdir/production.env" TENDERSCOUT_ALLOWED_HOSTS)"
for host in "${prod_hosts[@]}"; do
  [ -n "$host" ] || continue
  for e in dev staging; do
    grep -qF -- "$host" "$envdir/$e.env" && fail "$e.env names the production host $host"
  done
done

# Deployed environments: production settings module, its own APP_ENV, TLS on.
for e in staging production; do
  f="$envdir/$e.env"
  [ "$(value "$f" DJANGO_SETTINGS_MODULE)" = config.settings.production ] \
    || fail "$e.env must use config.settings.production"
  [ "$(value "$f" APP_ENV)" = "$e" ] || fail "$e.env must set APP_ENV=$e"
  [ "$(value "$f" TENDERSCOUT_TLS_MODE)" != off ] || fail "$e.env must not set TENDERSCOUT_TLS_MODE=off"
  grep -qE '^(DATABASE_URL|REDIS_URL)=' "$f" && fail "$e.env must give DATABASE_URL and REDIS_URL as *_FILE"
done

# No secret values in any settings file or in .env.example: secrets come from mounted files.
secrets='TENDERSCOUT_SECRET_KEY|ANTHROPIC_API_KEY|CLAUDE_CODE_OAUTH_TOKEN|S3_ACCESS_KEY|S3_SECRET_KEY'
secrets+='|GITHUB_APP_PRIVATE_KEY|SEARCH_API_KEY|DATA_ENCRYPTION_KEY|SENTRY_DSN|SSO_CLIENT_SECRET'
secrets+='|TELEGRAM_BOT_TOKEN|TELEGRAM_WEBHOOK_SECRET|SMTP_PASSWORD|WA_ACCESS_TOKEN|WA_APP_SECRET'
secrets+='|WA_VERIFY_TOKEN'
for f in "$envdir"/*.env .env.example; do
  [ -f "$f" ] || continue
  grep -qE "^($secrets)=.+|^[A-Z_]*(PASSWORD|SECRET|TOKEN)=.+" "$f" \
    && fail "$f holds a secret value (use the *_FILE setting)"
done
for pattern in '.env' '.env.*' '!.env.example' '/build/' '.venv/' 'compliance_status.yaml'; do
  grep -qxF -- "$pattern" .gitignore || fail ".gitignore must hold $pattern"
done
# Our compliance status is never tracked, not even with `git add --force` (blueprint §12.3).
[ -z "$(git ls-files '*compliance_status*')" ] || fail "a compliance status file is tracked by Git"
# Nor under another name: lines of the seed file, or of what `compliance_register show` prints.
# The items are those of src/tenderscout/compliance/items.py; .gitleaks.toml has them too, for CI.
items='CERT_OF_INCORPORATION|CR12|KRA_PIN|TAX_COMPLIANCE|ETIMS_REGISTERED|SINGLE_BUSINESS_PERMIT'
items+='|AGPO_CERT|ICTA_ACCREDITATION|ISO_9001|ISO_27001|ODPC_REGISTRATION|EGP_SUPPLIER_REG'
items+='|AUDITED_ACCOUNTS_YEARS|TURNOVER_AVG_3Y|YEARS_IN_BUSINESS|BANK_REFERENCE|COMPANY_PROFILE'
items+='|POWER_OF_ATTORNEY|BID_SECURITY_FACILITY'
answer="[\"']?(true|false|held|not held|[0-9])"
line="^[[:space:]\"'-]*((✅|❌|❓) )?($items)[\"']?[[:space:]]*[:=][[:space:]]*$answer"
while IFS= read -r f; do
  fail "$f holds our compliance status"
done < <(git -c core.quotePath=false grep -lIiE -e "$line" \
  -- ':!tests/compliance/test_seed.py' || true) # the blueprint's examples; gitleaks checks them
# No certificate, CV, ID or export (§12.3, §16). Documents are tracked in two folders only: the
# portals' own terms, and the made-up samples of the tests.
documents='\.(pdf|docx?|docm|xlsx?|xlsm|pptx?|odt|ods|rtf|jpe?g|png|tiff?|heic|webp|zip|7z|rar)$'
while IFS= read -r f; do
  fail "$f is a document: certificates, CVs and exports never go into Git"
done < <(git -c core.quotePath=false ls-files | grep -iE "$documents" \
  | grep -vE '^(docs/portal-terms|tests/fixtures/documents)/' || true)

# DEBUG is never switched on in settings; the environment is read only by the settings modules.
if grep -rnE '^\s*DEBUG\s*=\s*True' src/config; then fail "DEBUG = True in settings"; fi
if grep -rnE 'os\.environ|os\.getenv' src --include=*.py \
     | grep -vE '^src/(config/settings/|manage\.py|config/wsgi\.py)' | grep -v '/tests/'; then
  fail "environment read outside the settings modules (use settings.TENDERSCOUT_ENV)"
fi

# TLS verification is never switched off.
if grep -rnE "verify\s*=\s*False|CERT_NONE|check_hostname\s*=\s*False|_create_unverified_context" \
     --include=*.py src tools gunicorn.conf.py; then
  fail "TLS certificate verification is disabled"
fi

# Unsafe calls in application code; SQL is never built from strings (bound parameters only).
if grep -rnE "\b(eval|exec)\(|pickle\.loads?\(|yaml\.load\(|shell\s*=\s*True|os\.system\(|\.extra\(|RawSQL\(|mark_safe\(|csrf_exempt|AllowAny|CORS_ALLOW_ALL_ORIGINS" \
     src --include=*.py | grep -v '/tests/'; then
  fail "eval/exec, unsafe deserialisation, shell, raw SQL helpers, csrf_exempt, AllowAny or open CORS in application code"
fi

[ "$bad" -eq 0 ] && echo "Config guards: OK"
exit "$bad"
