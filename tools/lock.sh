#!/usr/bin/env bash
# tools/lock.sh: regenerate the hashed lockfiles from pyproject.toml (3D §3.2 "pin exact versions",
# §5.3.1; S3-SSC-11). requirements.txt holds the runtime dependencies only (the release image
# installs nothing else); requirements-dev.txt adds the [dependency-groups] dev tools and is
# constrained to the same runtime versions. Both carry sha256 hashes so `pip install
# --require-hashes` refuses anything changed in transit. Run after editing a pin; commit both files.
# pip-tools has no dependency-groups support yet, so the dev input is written to build/ first.
# D-12: Module name lock.sh | change list in CHANGELOG.md
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PYTHON:-.venv/bin/python}"
mkdir -p build

"$PY" -m piptools compile --quiet --strip-extras --generate-hashes --allow-unsafe \
  --no-header --output-file requirements.txt pyproject.toml

"$PY" - <<'PYEOF' > build/requirements-dev.in
import tomllib
data = tomllib.load(open("pyproject.toml", "rb"))
print("-c ../requirements.txt")
for line in data["project"]["dependencies"] + data["dependency-groups"]["dev"]:
    print(line)
PYEOF

"$PY" -m piptools compile --quiet --strip-extras --generate-hashes --allow-unsafe \
  --no-header --output-file requirements-dev.txt build/requirements-dev.in

echo "Lockfiles: requirements.txt ($(grep -c '==' requirements.txt) pins)," \
  "requirements-dev.txt ($(grep -c '==' requirements-dev.txt) pins)"
