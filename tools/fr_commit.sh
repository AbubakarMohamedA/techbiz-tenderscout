#!/usr/bin/env bash
# Complete an FR and commit it locally:  tools/fr_commit.sh FR-012
set -euo pipefail
FR="$1"
PY="${PYTHON:-python3}"                         # override with PYTHON=python if needed
"$PY" tools/progress.py --check "$FR"          # every checklist item except "Commit" must be ticked
make check                                      # ruff + mypy + full pytest suite must pass
"$PY" tools/progress.py --done "$FR"           # status -> DONE, tick the Commit box
TITLE=$(grep -m1 "^##### $FR: " docs/FR_REGISTER.md | sed "s/^##### $FR: //")
git add -A
git commit -m "$FR: $TITLE" -m "Checklist complete; tests green. $("$PY" tools/progress.py | sed -n 2p | xargs)"
"$PY" tools/progress.py
