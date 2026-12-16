"""Make the e-GP test fixtures from the recorded samples (FR-011).

    .venv/bin/python tools/egp_fixtures.py ~/Projects/mobile/tender/portal-samples/raw/egp

Writes the response bodies, without the fields that can name a person, to tests/fixtures/egp/.
Stops if an e-mail address or phone number is left in the result.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from tenderscout.portals.egp.parse import without_people  # noqa: E402

LISTS = {
    "112-xcommon-get-ten-tab-tender-details.json": "active-page-1.json",
    "213-xcommon-get-ten-tab-tender-details.json": "active-page-2.json",
}
NOTICES = {
    "115-tender-get-tender-details-0-41495-1-0.json": "notice-41495.json",
    "215-tender-get-tender-details-0-41361-1-0.json": "notice-41361.json",
    "219-tender-get-tender-details-0-41449-1-0.json": "notice-41449.json",
    "223-tender-get-tender-details-0-41447-1-0.json": "notice-41447.json",
    "227-tender-get-tender-details-0-41410-1-0.json": "notice-41410.json",
}
TYPES = {
    "111-xcommon-get-master-procurementtype.json": "procurement-types.json",
}
LEFT_OVER = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\+?254[ -]?\d{9}|\b0[17]\d{8}\b")


def main(samples: Path) -> None:
    out = ROOT / "tests" / "fixtures" / "egp"
    out.mkdir(parents=True, exist_ok=True)
    for source, target in (LISTS | NOTICES | TYPES).items():
        recorded = json.loads((samples / source).read_text(encoding="utf-8"))
        body = json.loads(recorded["body"])
        if isinstance(body, dict):  # the procurement types are a bare list
            body["respData"] = without_people(body["respData"])
        text = json.dumps(body, ensure_ascii=False, indent=1) + "\n"
        found = LEFT_OVER.findall(text)
        if found:
            raise SystemExit(f"{source}: personal data left: {len(found)} matches")
        (out / target).write_text(text, encoding="utf-8")
        print(f"{source} -> {target} ({len(text)} bytes)")


if __name__ == "__main__":
    main(Path(sys.argv[1]).expanduser())
