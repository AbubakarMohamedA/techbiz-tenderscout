#!/usr/bin/env bash
# tools/lock.sh: regenerate the hashed lockfiles from pyproject.toml. requirements.txt holds the
# runtime dependencies only (the release installs nothing else); requirements-dev.txt adds the
# [dependency-groups] dev tools, constrained to the same runtime versions. Both carry sha256
# hashes so `pip install --require-hashes` refuses anything changed in transit.
# torch comes from PyTorch's CPU-only index ([tool.uv.sources] in pyproject.toml, ADR 0013). Each
# lockfile starts with that index as an --extra-index-url line so pip finds the +cpu wheels; the
# hashes still pin every file.
# requirements-parser.txt is the part of requirements.txt that the parser container installs
# (tools/parser_lock.py, ADR 0052).
# Run after editing a pin; commit all three files. Uses uv if it is installed, otherwise pip-tools
# (pip install pip-tools into .venv first; pip-tools is not in the lockfiles).
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PYTHON:-.venv/bin/python}"
TORCH_INDEX="https://download.pytorch.org/whl/cpu"
mkdir -p build

if command -v uv >/dev/null; then
  # uv applies [tool.uv.sources] to pyproject.toml inputs, so both files compile from it.
  uv_compile() { # $1 output, then extra options
    local out="$1"
    shift
    uv pip compile --quiet --python-version 3.14 --generate-hashes --no-header \
      --output-file "$out" "$@" pyproject.toml
  }
  uv_compile requirements.txt
  uv_compile requirements-dev.txt --group dev --constraint requirements.txt
else
  # pip-tools ignores [tool.uv.sources]; torch==X also matches X+cpu, which pip prefers.
  "$PY" - <<'PYEOF' > build/requirements-dev.in
import tomllib
with open("pyproject.toml", "rb") as handle:
    data = tomllib.load(handle)
print("-c ../requirements.txt")
for line in data["project"]["dependencies"] + data["dependency-groups"]["dev"]:
    print(line)
PYEOF
  pt_compile() { # $1 output, $2 input
    "$PY" -m piptools compile --quiet --strip-extras --generate-hashes --allow-unsafe \
      --no-header --extra-index-url "$TORCH_INDEX" --output-file "$1" "$2"
  }
  pt_compile requirements.txt pyproject.toml
  pt_compile requirements-dev.txt build/requirements-dev.in
fi

for f in requirements.txt requirements-dev.txt; do
  grep -v -e '--extra-index-url' "$f" > "build/$f.tmp" || true
  printf -- '--extra-index-url %s\n' "$TORCH_INDEX" | cat - "build/$f.tmp" > "$f"
  rm "build/$f.tmp"
done
"$PY" tools/parser_lock.py

echo "Lockfiles: requirements.txt ($(grep -c '==' requirements.txt) pins)," \
  "requirements-dev.txt ($(grep -c '==' requirements-dev.txt) pins)," \
  "requirements-parser.txt ($(grep -c '==' requirements-parser.txt) pins)"
