#!/usr/bin/env bash
# tools/check-headers.sh: D-12 module header gate (Std Annex 9, p.142; master §6; 3D §4.2, §6 step 2).
# D-12: Module name check-headers.sh | change list in CHANGELOG.md
#
# - Python modules (src/, tools/*.py, gunicorn.conf.py) and SQL (db/): fields 1-11 of 3D §4.2 (Module
#   name, Purpose, Description, Original author, Original implementation date, Sample execute, CHANGE
#   CONTROL LIST) in the module docstring or header comment, within the first 45 lines.
# - Tests (test_*.py, conftest.py, tests/): Module name, Purpose and CHANGE CONTROL LIST (the test IDs
#   are in Purpose).
# - Scripts and settings (tools/*.sh, api/, config/environments/, .github/, .semgrep/, the .po
#   catalogue, pyproject.toml and the lint/secret-scan settings): a "D-12: Module name" line.
# - Empty __init__.py files (package markers with no code) are exempt (3D §4.2 allows tool-owned or
#   empty files to be exempt); so are JSON files, which cannot hold comments (renovate.json).
# - In CI, with CHANGE_ID (for example CR-0052) and BASE_REF set, every changed Python or SQL module
#   must carry that change ID in its change list (3D §4.2 "Enforcement").
set -euo pipefail
cd "$(dirname "$0")/.."

fail=0
report() { echo "D-12 header: $1"; fail=1; }

full_fields=('Module name' 'Purpose' 'Description' 'Original author' 'Original implementation date' 'Sample execute' 'CHANGE CONTROL LIST')
test_fields=('Module name' 'Purpose' 'CHANGE CONTROL LIST')

check_fields() { # $1 file, rest: fields
  local file=$1; shift
  local head; head=$(head -n 45 "$file")
  local field
  for field in "$@"; do
    grep -qF -- "$field" <<<"$head" || report "$file lacks '$field'"
  done
}

count=0
while IFS= read -r -d '' f; do
  [ -s "$f" ] || { [[ "$f" == */__init__.py ]] && continue; }
  case "$f" in
    */test_*.py|*/conftest.py|conftest.py|tests/*) check_fields "$f" "${test_fields[@]}" ;;
    *) check_fields "$f" "${full_fields[@]}" ;;
  esac
  count=$((count + 1))
done < <(find src tests tools db conftest.py gunicorn.conf.py -type f \( -name '*.py' -o -name '*.sql' \) \
           -not -path '*/__pycache__/*' -print0)

while IFS= read -r -d '' f; do
  head -n 12 "$f" | grep -q 'D-12: Module name' || report "$f lacks a 'D-12: Module name' line"
  count=$((count + 1))
done < <(find tools api config/environments .github .semgrep src -type f \
           \( -name '*.sh' -o -name '*.yml' -o -name '*.yaml' -o -name '*.env' -o -name '*.po' \) -print0 2>/dev/null; \
         printf '%s\0' pyproject.toml .gitleaks.toml .gitignore .semgrepignore)

# Change ID in the change list of every changed module (CI only).
if [ -n "${CHANGE_ID:-}" ] && [ -n "${BASE_REF:-}" ] && git rev-parse --git-dir >/dev/null 2>&1; then
  [[ "$CHANGE_ID" =~ ^CR-[0-9]{4,}$ ]] || { echo "CHANGE_ID must look like CR-0052"; exit 2; }
  while IFS= read -r f; do
    [ -s "$f" ] || continue
    head -n 60 "$f" | grep -qF -- "$CHANGE_ID" || report "$f: change list has no line for $CHANGE_ID"
  done < <(git diff --name-only --diff-filter=AM "origin/$BASE_REF"...HEAD -- '*.py' 'db/*.sql')
fi

[ "$fail" -eq 0 ] && echo "D-12 headers: OK ($count files)"
exit "$fail"
