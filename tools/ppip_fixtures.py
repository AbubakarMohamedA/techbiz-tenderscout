"""Make the PPIP test fixtures from the recorded samples (FR-009).

    .venv/bin/python tools/ppip_fixtures.py ~/Projects/mobile/tender/portal-samples/raw/ppip

Writes the response bodies, without personal data (tenderscout.portals.ppip.privacy), to
tests/fixtures/ppip/. Stops if an e-mail address or phone number is left in the result.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from tenderscout.portals.ppip.privacy import scrub  # noqa: E402

FIXTURES = {
    "117-active-tenders.json": "active-tenders-page-1.json",
    "118-active-tenders.json": "active-tenders-page-2.json",
    "119-active-tenders.json": "active-tenders-title-system.json",
}
LEFT_OVER = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\+?254\d{9}|\b0[17]\d{8}\b")


def main(samples: Path) -> None:
    out = ROOT / "tests" / "fixtures" / "ppip"
    out.mkdir(parents=True, exist_ok=True)
    for source, target in FIXTURES.items():
        recorded = json.loads((samples / source).read_text(encoding="utf-8"))
        body = scrub(json.loads(recorded["body"]))
        text = json.dumps(body, ensure_ascii=False, separators=(",", ":")) + "\n"
        found = LEFT_OVER.findall(text)
        if found:
            raise SystemExit(f"{source}: personal data left: {len(found)} matches")
        (out / target).write_text(text, encoding="utf-8")
        print(f"{source} -> {target} ({len(text)} bytes)")


if __name__ == "__main__":
    main(Path(sys.argv[1]).expanduser())
