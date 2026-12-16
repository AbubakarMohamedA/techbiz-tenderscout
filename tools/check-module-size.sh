#!/usr/bin/env bash
# tools/check-module-size.sh: module size, about 250 lines of code per file. Ruff's PLR rules
# (max-statements 40) and mccabe (complexity 10) check each function; this script checks whole
# files: Python in src/, tests/ and tools/ and the shell scripts in tools/, counting lines that are
# not blank and not comments. Generated migrations are skipped. A file over the limit triggers a
# review, not an automatic split: list it in ALLOW with the reason.
set -euo pipefail
cd "$(dirname "$0")/.."

limit=250
# Reviewed exceptions: "path|reason".
ALLOW=(
  "src/tenderscout/facts/store.py|one flow: save, choose, derive and copy a tender's facts; split when stage 3 next changes it"
  "tests/facts/test_dates.py|many small date cases from real tender documents"
  "tests/portals/test_ppip_adapter.py|many small cases from recorded PPIP pages"
  "src/tenderscout/portals/ledger.py|one flow: fingerprint, compare and record what was read; split when FR-017 next changes it"
  "tests/portals/test_gate.py|many small category cases on both portals"
  "tests/portals/test_ledger.py|many small new, changed and cancelled cases on both portals"
)

bad=0
count=0
while IFS= read -r -d '' f; do
  count=$((count + 1))
  n=$(grep -cvE '^\s*($|#)' "$f" || true)
  if [ "$n" -gt "$limit" ]; then
    allowed=0
    for a in "${ALLOW[@]+"${ALLOW[@]}"}"; do [ "${a%%|*}" = "$f" ] && allowed=1; done
    [ "$allowed" -eq 1 ] || { echo "Module size: $f has $n lines of code (limit $limit; review or split)"; bad=1; }
  fi
done < <(find src tests tools -type f \( -name '*.py' -o -name '*.sh' \) -not -path '*/migrations/*' -print0)

[ "$bad" -eq 0 ] && echo "Module size: OK ($count Python and shell files; functions checked by Ruff)"
exit "$bad"
