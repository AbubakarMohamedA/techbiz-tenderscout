"""Make src/tenderscout/catalogue/sample.yaml from the synthesis of the 21 analysed tenders (FR-024).

    .venv/bin/python tools/catalogue_sample.py /path/to/tender

The folder holds synthesis/compliance-catalogue.yaml and registry.json. Each tender's reference, method
and check by a person come from tests/golden (FR-075). Takes only what the catalogue shows; stops when
anything looks like a contact detail.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "src" / "tenderscout" / "catalogue"
HEADER = """\
# The catalogue items of the 21 analysed tenders (blueprint §15.5, version 1). Made by
# tools/catalogue_sample.py: do not edit. No person has checked a tender with `checked: false`.
"""
CONTACT = re.compile(
    r"[\w.+-]+@[\w-]+\.\w|\+?254[\d -]{8,}|\b07\d{8}\b|\b(Mr|Mrs|Ms|Dr|Eng)\.? [A-Z]"
)
OUTSIDE = {"-": "PER_BID", "portfolio": "PORTFOLIO", "staff profiles": "STAFF"}


def tenders(registry: dict[str, Any]) -> dict[str, dict[str, Any]]:
    found = {}
    for file in sorted((ROOT / "tests" / "golden").glob("T*/expected.json")):
        data = json.loads(file.read_text(encoding="utf-8"))
        identity = data["identity"]
        packs = re.findall(
            r"egp/(\d+)_", " ".join(registry[file.parent.name]["sources"])
        )
        method = identity["method"]
        found[file.parent.name] = {
            "reference": identity["reference"]["value"].split(" (")[0],
            "egp_id": packs[0] if packs else None,
            "method": "OPEN" if method == "RFB" else method,  # ADR 0009
            "entity_type": identity["entity_type"],
            "checked": bool(data["verified_by"] and data["verified_on"]),
        }
    return found


def answers(register_keys: list[str], own_key: str) -> dict[str, str | None]:
    raw = register_keys[0]
    if raw in OUTSIDE:
        return {"answered_by": OUTSIDE[raw], "answer_key": None}
    return {"answered_by": "REGISTER", "answer_key": raw.removeprefix("new:")}


def item(row: dict[str, Any], key: str) -> dict[str, Any]:
    threshold = row["typical_threshold"]
    return {
        "key": key,
        "item": row["item"],
        "kind": row["kind"],
        "stage": "OTHER" if row["stage"] == "PROCESS" else row["stage"],
        "level": "INDIVIDUAL" if row["level"] == "KEY_STAFF" else "FIRM",
        **answers([row["compliance_register_key"]], key),
        "typical_threshold": None if threshold == "-" else threshold,
        "issuing_body": row["issuing_body"],
        "validity": row["validity"],
        "lead_time": row["lead_time"],
        "official_sources": row["official_sources"],
        "knockout": row["knockout"],
        "tenders": row["tenders"],
        "citations": row["example_citations"],
    }


def main(folder: Path) -> None:
    source = yaml.safe_load(
        (folder / "synthesis" / "compliance-catalogue.yaml").read_text(encoding="utf-8")
    )
    registry = json.loads((folder / "registry.json").read_text(encoding="utf-8"))
    rules = yaml.safe_load((FOLDER / "rules.yaml").read_text(encoding="utf-8"))
    keys = {rule["sample"]: key for key, rule in rules["items"].items()}
    missing = {row["key"] for row in source["items"]} ^ set(keys)
    if missing or max(Counter(keys.values()).values()) > 1:
        sys.exit(f"rules.yaml and the synthesis differ: {sorted(missing)}")
    result = {
        "tenders": tenders(registry),
        "items": [item(row, keys[row["key"]]) for row in source["items"]],
    }
    text = yaml.safe_dump(result, sort_keys=False, allow_unicode=True, width=100)
    if contact := CONTACT.search(text):
        sys.exit(f"looks like a contact detail: {contact.group()!r}")
    (FOLDER / "sample.yaml").write_text(HEADER + text, encoding="utf-8")
    print(f"{len(result['items'])} items of {len(result['tenders'])} tenders")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
