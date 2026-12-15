#!/usr/bin/env bash
# tools/audit-deps.sh: pip-audit on both lockfiles (tools/verify.sh step 5 and CI).
# torch is pinned as the CPU build, e.g. 2.15.0+cpu, from PyTorch's index (ADR 0013). PyPI does
# not know that local version, so `--strict` would fail. Advisories are filed against the upstream
# version, so each lockfile is audited as a copy with the +cpu label removed.
set -euo pipefail
cd "$(dirname "$0")/.."
PIP_AUDIT="${PIP_AUDIT:-.venv/bin/pip-audit}"
mkdir -p build

for f in requirements.txt requirements-dev.txt; do
  sed -E 's/^(torch==[0-9.]+)\+cpu/\1/' "$f" > "build/audit-$f"
  "$PIP_AUDIT" --strict --progress-spinner off --disable-pip --require-hashes -r "build/audit-$f"
done
