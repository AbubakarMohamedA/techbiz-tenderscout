#!/usr/bin/env bash
# tools/verify.sh: run the local pull-request gates in 3D §6 order (Django column) and stop at the first
# failure. Run before every push. CI (.github/workflows/ci.yml) runs the same gates plus SAST, secret
# scanning, the contract tools, the integration job, the SBOM and the release stages.
#
#   tools/verify.sh            all local gates (no database needed)
#   tools/verify.sh --with-db  also the pgTAP database tests and the integration tests against PostgreSQL
#                              (tools/test-db.sh, tools/test-int.sh; local PostgreSQL superuser connection)
# The virtual environment is .venv/ (BOOTSTRAP_PYTHON overrides the interpreter used to create it; it must be
# Python 3.14 or later, .python-version: for example `uv venv --python 3.14 .venv` or BOOTSTRAP_PYTHON=python3.14; PYTHON is the interpreter the other tools run, default .venv/bin/python).
# D-12: Module name verify.sh | change list in CHANGELOG.md
set -euo pipefail
cd "$(dirname "$0")/.."

with_db=0
for arg in "$@"; do
  case "$arg" in
    --with-db) with_db=1 ;;
    *) echo "unknown option $arg"; exit 2 ;;
  esac
done
step() { echo; echo "== $*"; }
V=.venv/bin
code=(src tests tools conftest.py gunicorn.conf.py)

step "1 Install from the hashed lockfile"
[ -x "$V/python" ] || "${BOOTSTRAP_PYTHON:-python3}" -m venv .venv
"$V/python" -c 'import sys; sys.exit(sys.version_info < (3, 14))' \
  || { echo ".venv is not Python 3.14+ (.python-version): remove it and set BOOTSTRAP_PYTHON=python3.14"; exit 1; }
"$V/python" -m pip install --quiet --disable-pip-version-check --require-hashes --no-deps \
  -r requirements-dev.txt
"$V/python" -m pip check

step "2 Format and lint (Ruff: format --check; check with B, S, DJ, I, C90, PLR, UP)"
"$V/ruff" format --check "${code[@]}"
"$V/ruff" check "${code[@]}"
step "2 Type check (mypy strict, django-stubs, djangorestframework-stubs)"
"$V/mypy"
step "2 D-12 headers, module size, configuration guards, English/Kiswahili, traceability"
tools/check-headers.sh
tools/check-module-size.sh
tools/check-config-guards.sh
# Django's own compiler for the Kiswahili catalogue (GNU gettext's msgfmt; ADR 0003 item 5), run from
# src/ without settings so it compiles exactly src/*/locale; the gate then checks the built .mo.
command -v msgfmt >/dev/null || { echo "GNU gettext (msgfmt) is not installed: apt install gettext"; exit 1; }
(cd src && env -u DJANGO_SETTINGS_MODULE "../$V/django-admin" compilemessages)
"$V/python" tools/check_l10n.py
tools/check-traceability.sh

step "3 Unit and HTTP tests with the coverage floor (80 %; pytest-cov fail_under)"
"$V/pytest" -q -m "not integration" --cov
step "3 Deployment check (manage.py check --deploy for test, uat and prod)"
tools/check-deploy.sh

if [ "$with_db" -eq 1 ]; then
  step "3 Database unit tests (pgTAP)"
  tools/test-db.sh
  step "3 Integration tests (PostgreSQL, service login)"
  tools/test-int.sh
fi

step "5 Dependency audit (pip-audit on both lockfiles)"
"$V/pip-audit" --strict --progress-spinner off --disable-pip --require-hashes -r requirements.txt
"$V/pip-audit" --strict --progress-spinner off --disable-pip --require-hashes -r requirements-dev.txt

echo
echo "All local gates passed."
