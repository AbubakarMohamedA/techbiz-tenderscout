#!/usr/bin/env bash
# tools/fetch-pgtap.sh: fetch pgTAP's pure-SQL source at a pinned tag, check its SHA-256, and build
# .tools/pgtap/pgtap.sql (git-ignored). Used by tools/test-db.sh when the pgtap extension is not
# installed on the server (S3-SSC-03: pinned and verified third-party code).
# D-12: Module name fetch-pgtap.sh | change list in CHANGELOG.md
set -euo pipefail
cd "$(dirname "$0")/.."

version=1.3.4
sha256=383ecd73edfd1c7ed5f3b835134ee1fe74e201ee31599346c92ea029b65dcdce
url="https://raw.githubusercontent.com/theory/pgtap/v${version}/sql/pgtap.sql.in"
out=.tools/pgtap
mkdir -p "$out"

if [ ! -f "$out/pgtap.sql.in" ] || ! echo "$sha256  $out/pgtap.sql.in" | sha256sum -c --status; then
  curl --fail --silent --show-error --location --proto '=https' --tlsv1.2 -o "$out/pgtap.sql.in.part" "$url"
  echo "$sha256  $out/pgtap.sql.in.part" | sha256sum -c --status || { echo "pgTAP checksum mismatch"; rm -f "$out/pgtap.sql.in.part"; exit 1; }
  mv "$out/pgtap.sql.in.part" "$out/pgtap.sql.in"
fi
sed -e 's,MODULE_PATHNAME,pgtap,g' -e 's,__OS__,linux,g' -e 's,__VERSION__,1.3,g' "$out/pgtap.sql.in" > "$out/pgtap.sql"
echo "pgTAP $version: $out/pgtap.sql"
