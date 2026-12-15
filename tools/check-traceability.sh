#!/usr/bin/env bash
# tools/check-traceability.sh: references in code and documents point at things that exist.
# 1. Every S3-xxx-nn requirement ID cited exists in docs/playbooks/PLAYBOOK-3S-Web-Backend-Standards.md
#    (3D §8 D-03/D-24 traceability; no invented IDs).
# 2. Every D-14 reference (HC-nnn) in code, SQL and settings is in docs/d14-register.md, and every
#    register entry is referenced somewhere (3D §4.10, §8 "a search report of all D-14: references").
# 3. Every test file named in a module header's "Unit tests" field exists.
# D-12: Module name check-traceability.sh | change list in CHANGELOG.md
set -euo pipefail
cd "$(dirname "$0")/.."

bad=0
standard=docs/playbooks/PLAYBOOK-3S-Web-Backend-Standards.md
register=docs/d14-register.md
scan=(src tests tools db config api .github .semgrep conftest.py gunicorn.conf.py pyproject.toml
      README.md SECURITY.md docs/adr docs/d14-register.md)

known=$(grep -oE 'S3-[A-Z]{3}-[0-9]{2}' "$standard" | sort -u)
cited=$( (grep -rhoE --exclude-dir=__pycache__ 'S3-[A-Z]{3}-[0-9]{2}' "${scan[@]}" 2>/dev/null || true) | sort -u)
for id in $cited; do
  grep -qx "$id" <<<"$known" || { echo "Traceability: $id is not in $standard"; bad=1; }
done

refs=$( (grep -rhoE --exclude-dir=__pycache__ 'HC-[0-9]{3}' src db config gunicorn.conf.py 2>/dev/null || true) | sort -u)
entries=$(grep -oE '^\| HC-[0-9]{3}' "$register" | tr -d '| ' | sort -u)
for id in $refs; do
  grep -qx "$id" <<<"$entries" || { echo "Traceability: $id is used in code but not in $register"; bad=1; }
done
for id in $entries; do
  grep -qx "$id" <<<"$refs" || { echo "Traceability: $id is in $register but no module references it"; bad=1; }
done

tests_named=$( (grep -rhE --exclude-dir=__pycache__ '^ ?Unit tests *:' src tests tools db conftest.py gunicorn.conf.py 2>/dev/null || true) \
  | grep -oE '(src|tests|db|tools)/[A-Za-z0-9_./-]+\.(py|sql|sh)' | sort -u)
for path in $tests_named; do
  [ -f "$path" ] || { echo "Traceability: header names $path, which does not exist"; bad=1; }
done

[ "$bad" -eq 0 ] && echo "Traceability: OK ($(wc -w <<<"$cited") S3 IDs, $(wc -w <<<"$entries") D-14 entries, $(wc -w <<<"$tests_named") test files named)"
exit "$bad"
