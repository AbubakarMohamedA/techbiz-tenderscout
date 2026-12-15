#!/usr/bin/env bash
# tools/verify.sh: every local gate, stopping at the first failure. `make check` is the core (lint,
# format, types, tests with coverage); this adds the repository guards, the deployment check,
# Semgrep, gitleaks and the dependency audit. CI (.github/workflows/ci.yml) runs the same gates.
#   tools/verify.sh                 all local gates
#   tools/verify.sh --release       also build the release and probe it (tools/build-release.sh --check)
set -euo pipefail
cd "$(dirname "$0")/.."

release=0
for arg in "$@"; do
  case "$arg" in
    --release) release=1 ;;
    *) echo "unknown option $arg"; exit 2 ;;
  esac
done
step() { echo; echo "== $*"; }
V=.venv/bin

step "1 make check: install from the hashed lockfile, Ruff, format, mypy, pytest with coverage"
make --no-print-directory check

step "2 Module size, configuration guards, shell scripts"
tools/check-module-size.sh
tools/check-config-guards.sh
if command -v shellcheck >/dev/null; then shellcheck tools/*.sh; else echo "shellcheck not installed: skipped"; fi

step "3 Deployment check (manage.py check --deploy for staging and production)"
tools/check-deploy.sh

step "4 Semgrep (.semgrep/) and gitleaks"
if command -v semgrep >/dev/null; then
  semgrep scan --config .semgrep --error --metrics off --quiet
else
  echo "semgrep not installed: skipped (CI runs it)"
fi
if command -v gitleaks >/dev/null; then
  gitleaks dir --config .gitleaks.toml --redact --no-banner .
else
  echo "gitleaks not installed: skipped (CI runs it)"
fi

step "5 Dependency audit (pip-audit on both lockfiles)"
"$V/pip-audit" --strict --progress-spinner off --disable-pip --require-hashes -r requirements.txt
"$V/pip-audit" --strict --progress-spinner off --disable-pip --require-hashes -r requirements-dev.txt

if [ "$release" -eq 1 ]; then
  step "6 Release build and probe"
  tools/build-release.sh --check
fi

echo
echo "All local gates passed."
