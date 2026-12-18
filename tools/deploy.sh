#!/usr/bin/env bash
# tools/deploy.sh: deploy the checked-out commit with the Compose stack (FR-049, ADR 0053).
#   tools/deploy.sh staging [up]   this laptop: main only, clean tree (make staging-up)
#   tools/deploy.sh staging down   stop staging; volumes and data are kept (make staging-down)
#   tools/deploy.sh prod [up]      production: only inside the GitHub job `deploy-production`,
#                                  which waits for a reviewer of the `production` environment
#   tools/deploy.sh prod down
# Steps of `up`: build the images (tagged with the commit), start PostgreSQL, Redis and S3, migrate,
# prepare the bucket, start everything, wait until /health/ready answers.
# Staging makes its own internal secrets once, in STAGING_SECRETS_DIR (default
# ~/.config/tenderscout/staging, mode 700, files 600), and never prints them; the Claude token is
# given by a person. Production never makes secrets: TENDERSCOUT_SECRETS is the folder the server's
# secret manager writes.
# TENDERSCOUT_COMPOSE overrides the compose program (default .venv/bin/podman-compose).
# DEPLOY_ONLY="api worker-default ..." starts only those services at the end, e.g. a trial without
# `beat` and `worker-crawl`, so that nothing reads the portals.
set -euo pipefail
cd "$(dirname "$0")/.."

usage() { echo "usage: tools/deploy.sh staging|prod [up|down]" >&2; exit 2; }
fail() { echo "deploy: $*" >&2; exit 1; }

if [ "$#" -lt 1 ] || [ "$#" -gt 2 ]; then usage; fi
target="$1"
action="${2:-up}"
case "$target" in
  staging) envfile=config/environments/staging.env ;;
  prod) envfile=config/environments/production.env ;;
  *) usage ;;
esac
case "$action" in up | down) ;; *) usage ;; esac

compose_cmd="${TENDERSCOUT_COMPOSE:-.venv/bin/podman-compose}"
files=(-p "tenderscout-$target" -f docker/compose.stack.yml -f "docker/compose.$target.yml")
# The Telegram bot runs only when its channel is on (it cannot start without its token).
if grep -qE '^NOTIFY_CHANNELS=.*telegram' "$envfile"; then files+=(--profile telegram); fi
compose() { "$compose_cmd" "${files[@]}" "$@"; }

tag=$(git rev-parse --short=12 HEAD)
export TENDERSCOUT_IMAGE_TAG="$tag"

# The files the settings name as /run/secrets/tenderscout/<name>, and those of the stack itself.
needed_secrets() {
  sed -n 's|^[A-Z][A-Z0-9_]*_FILE=/run/secrets/tenderscout/||p' "$envfile"
  printf '%s\n' postgres_password s3.json s3_sse_kek grafana_admin_password
}

make_staging_secrets() { # $1 folder; writes only what is missing, never prints a value
  python3 - "$1" <<'PYEOF'
import base64, json, os, secrets, sys
folder = sys.argv[1]
os.makedirs(folder, mode=0o700, exist_ok=True)
os.chmod(folder, 0o700)

def read(name):
    with open(os.path.join(folder, name), encoding="utf-8") as handle:
        return handle.read().strip()

def write(name, make):
    path = os.path.join(folder, name)
    if os.path.exists(path):
        return
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(make() + "\n")

write("secret_key", lambda: secrets.token_urlsafe(64))
write("data_encryption_key", lambda: base64.b64encode(secrets.token_bytes(32)).decode())
write("postgres_password", lambda: secrets.token_hex(24))
write("database_url", lambda: f"postgresql://tenderscout:{read('postgres_password')}@postgres:5432/tenderscout")
write("redis_url", lambda: "redis://redis:6379/0")
write("s3_access_key", lambda: "tenderscout-" + secrets.token_hex(8))
write("s3_secret_key", lambda: secrets.token_hex(24))
write("s3_sse_kek", lambda: secrets.token_hex(32))
write("s3.json", lambda: json.dumps({"identities": [{
    "name": "tenderscout",
    "credentials": [{"accessKey": read("s3_access_key"), "secretKey": read("s3_secret_key")}],
    "actions": ["Admin", "Read", "Write", "List", "Tagging"],
}]}))
write("grafana_admin_password", lambda: secrets.token_urlsafe(24))
PYEOF
}

check_tree() {
  [ -z "$(git status --porcelain)" ] || fail "uncommitted changes: commit or stash them first"
}

if [ "$action" = down ]; then
  export TENDERSCOUT_SECRETS="${TENDERSCOUT_SECRETS:-${STAGING_SECRETS_DIR:-$HOME/.config/tenderscout/staging}}"
  compose down
  echo "$target stopped; its volumes are kept."
  exit 0
fi

if [ "$target" = staging ]; then
  [ "$(git rev-parse --abbrev-ref HEAD)" = main ] || fail "staging runs main only: git switch main"
  check_tree
  secrets_dir="${STAGING_SECRETS_DIR:-$HOME/.config/tenderscout/staging}"
  make_staging_secrets "$secrets_dir"
  export TENDERSCOUT_SECRETS="$secrets_dir"
  create=(--create)
else
  if [ "${GITHUB_ACTIONS:-}" != true ] || [ "${GITHUB_JOB:-}" != deploy-production ]; then
    fail "production is deployed only by the approved GitHub job deploy-production (docs/deployment.md)"
  fi
  [ "$(git rev-parse --abbrev-ref HEAD)" = main ] || git describe --exact-match --tags --match 'v*' >/dev/null 2>&1 \
    || fail "production runs main or a version tag only"
  check_tree
  if [ -z "${TENDERSCOUT_SECRETS:-}" ] || [ ! -d "$TENDERSCOUT_SECRETS" ]; then
    fail "TENDERSCOUT_SECRETS must name the folder of the server's secret files"
  fi
  create=()
fi

missing=()
while IFS= read -r name; do
  [ -f "$TENDERSCOUT_SECRETS/$name" ] || missing+=("$name")
done < <(needed_secrets | sort -u)
if [ "${#missing[@]}" -gt 0 ]; then
  fail "missing secret files in $TENDERSCOUT_SECRETS: ${missing[*]} (docs/deployment.md says where they come from)"
fi

compose build api
compose build worker-crawl worker-llm parser
compose up -d postgres redis s3
tries="${DEPLOY_HEALTH_TRIES:-30}"
wait_s="${DEPLOY_HEALTH_WAIT_S:-5}"
until_ok() { # $1 what, then the command
  local what="$1" i
  shift
  for ((i = 1; i <= tries; i++)); do
    if "$@" >/dev/null 2>&1; then return 0; fi
    sleep "$wait_s"
  done
  fail "$what not healthy after $tries tries: tools/deploy.sh $target down, then look at the logs"
}
until_ok postgres compose exec -T postgres pg_isready -U tenderscout -d tenderscout
compose run --rm api python src/manage.py migrate --noinput
compose run --rm api python src/manage.py storage_setup "${create[@]}"
read -r -a only <<< "${DEPLOY_ONLY:-}"
compose up -d "${only[@]}"
probe='import os, urllib.request as u; host = os.environ["TENDERSCOUT_ALLOWED_HOSTS"].split(",")[0]; '
probe+='u.urlopen(u.Request("http://127.0.0.1:8000/health/ready", headers={"Host": host, "X-Forwarded-Proto": "https"}), timeout=5)'
until_ok api compose exec -T api python -c "$probe"
echo "$target $tag is up"
