#!/usr/bin/env bash
# tools/check-module-size.sh: module size (3D §4.2 "Module size": about 250 lines per module, Annex 9
# "4 page rule of thumb", Std p.147). Ruff's PLR rules (max-statements 40) and mccabe (complexity 10)
# check each function (3D §5.3.7); this script checks whole files: Python in src/, tests/ and tools/,
# SQL in db/ and the shell scripts in tools/, counting lines that are not blank and not comments.
# A file over the limit triggers a review, not an automatic split: list it in ALLOW with the reason.
# D-12: Module name check-module-size.sh | change list in CHANGELOG.md
set -euo pipefail
cd "$(dirname "$0")/.."

limit=250
# Reviewed exceptions: "path|reason". None yet.
ALLOW=()

bad=0
count=0
while IFS= read -r -d '' f; do
  count=$((count + 1))
  case "$f" in
    *.sql) n=$(grep -cvE '^\s*($|--)' "$f" || true) ;;
    *) n=$(grep -cvE '^\s*($|#)' "$f" || true) ;;
  esac
  if [ "$n" -gt "$limit" ]; then
    allowed=0
    for a in "${ALLOW[@]+"${ALLOW[@]}"}"; do [ "${a%%|*}" = "$f" ] && allowed=1; done
    [ "$allowed" -eq 1 ] || { echo "Module size: $f has $n lines of code (limit $limit; review or split)"; bad=1; }
  fi
done < <(find src tests tools db -type f \( -name '*.py' -o -name '*.sql' -o -name '*.sh' \) -print0)

[ "$bad" -eq 0 ] && echo "Module size: OK ($count Python, SQL and shell files; functions checked by Ruff)"
exit "$bad"
