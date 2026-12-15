#!/usr/bin/env bash
# tools/lock.sh: regenerate the hashed lockfiles from pyproject.toml. requirements.txt holds the
# runtime dependencies only (the release installs nothing else); requirements-dev.txt adds the
# [dependency-groups] dev tools, constrained to the same runtime versions. Both carry sha256
# hashes so `pip install --require-hashes` refuses anything changed in transit.
# Run after editing a pin; commit both files. Uses uv if it is installed, otherwise pip-tools
# (pip install pip-tools into .venv first; pip-tools is not in the lockfiles).
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PYTHON:-.venv/bin/python}"
mkdir -p build

"$PY" - <<'PYEOF' > build/requirements-dev.in
import tomllib
with open("pyproject.toml", "rb") as handle:
    data = tomllib.load(handle)
print("-c ../requirements.txt")
for line in data["project"]["dependencies"] + data["dependency-groups"]["dev"]:
    print(line)
PYEOF

if command -v uv >/dev/null; then
  compile() { # $1 output, $2 input
    uv pip compile --quiet --python-version 3.14 --generate-hashes --no-header \
      --output-file "$1" "$2"
  }
else
  compile() {
    "$PY" -m piptools compile --quiet --strip-extras --generate-hashes --allow-unsafe \
      --no-header --output-file "$1" "$2"
  }
fi

compile requirements.txt pyproject.toml
compile requirements-dev.txt build/requirements-dev.in

echo "Lockfiles: requirements.txt ($(grep -c '==' requirements.txt) pins)," \
  "requirements-dev.txt ($(grep -c '==' requirements-dev.txt) pins)"
