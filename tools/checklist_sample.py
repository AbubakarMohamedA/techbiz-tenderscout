"""Make src/tenderscout/checklists/sample.yaml from the method checklists of the 21 analysed tenders
(FR-025).

    .venv/bin/python tools/checklist_sample.py /path/to/tender

The folder holds synthesis/checklists/<METHOD>.yaml. The tenders (reference, e-GP Tender ID, check by
a person) are those of the catalogue's sample.yaml (FR-024); methods the portals showed differently are
corrected (`CORRECTED`). An item the catalogue's rules.yaml recognises takes the catalogue's key, so the
learned tenders can be counted for it. Takes only what the checklists show; stops when anything looks
like a contact detail.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "tenderscout"
FOLDER = PACKAGE / "checklists"
HEADER = """\
# The method checklist items of the 21 analysed tenders (blueprint §15.10.1, version 1). Made by
# tools/checklist_sample.py: do not edit. No person has checked a tender with `checked: false`.
"""
CONTACT = re.compile(
    r"[\w.+-]+@[\w-]+\.\w|\+?254[\d -]{8,}|\b07\d{8}\b|\b(Mr|Mrs|Ms|Dr|Eng)\.? [A-Z]"
)
# The method the portal shows, where the analysis said otherwise
# (tender/portal-samples/category-check/RESULTS.md, 15 Dec 2026).
CORRECTED = {"T06": "RFP"}
STAGES = {"PROCESS": "OTHER"}
LEVELS = {"KEY_STAFF": "INDIVIDUAL"}
NONE = {None, "", "-"}


def tenders() -> dict[str, dict[str, Any]]:
    sample = yaml.safe_load((PACKAGE / "catalogue" / "sample.yaml").read_text("utf-8"))
    return {
        tid: tender | {"method": CORRECTED.get(tid, tender["method"])}
        for tid, tender in sample["tenders"].items()
    }


def catalogue_keys() -> dict[str, str]:
    rules = yaml.safe_load((PACKAGE / "catalogue" / "rules.yaml").read_text("utf-8"))
    return {rule["sample"]: key for key, rule in rules["items"].items()}


def read(folder: Path) -> list[dict[str, Any]]:
    """Every method file, the one with the most tenders first: its wording is kept."""
    files = [
        yaml.safe_load(path.read_text("utf-8"))
        for path in sorted((folder / "synthesis" / "checklists").glob("*.yaml"))
        if path.name != "key-aliases.yaml"
    ]
    return sorted(files, key=lambda f: (-f["sample_size"], f["method"]))


def citation(cited: dict[str, Any]) -> dict[str, Any]:
    return {
        name: cited[name]
        for name in ("tender", "file", "page", "sheet")
        if cited.get(name)
    }


def merge(files: list[dict[str, Any]], keys: dict[str, str]) -> list[dict[str, Any]]:
    items: dict[str, dict[str, Any]] = {}
    for method_file in files:
        for row in method_file["items"] + method_file.get("rare_items", []):
            source = row["item_key"]
            item = items.setdefault(source, _new(source, keys))
            item["tenders"] |= set(row["tenders"])
            if "stage" not in row:  # a rare item: question and tenders only
                item.setdefault("question", row["question"])
                continue
            stage = STAGES.get(row["stage"], row["stage"])
            if "stage" not in item:
                item |= _wording(row) | {"stage": stage}
            elif stage != item["stage"]:
                item["stage_by_method"][method_file["method"]] = stage
            item["citations"] += [citation(c) for c in row["example_citations"]]
    return [_finish(item) for item in items.values()]


def _new(source: str, keys: dict[str, str]) -> dict[str, Any]:
    known = source in keys
    return {
        "key": keys[source] if known else source.upper(),
        "source": source,
        "catalogue": known,
        "tenders": set(),
        "stage_by_method": {},
        "citations": [],
    }


def _wording(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "question": row["question"],
        "level": LEVELS.get(row["level"], "FIRM"),
        "wording": None if row["standard_wording"] in NONE else row["standard_wording"],
        "threshold": None if row["usual_threshold"] in NONE else row["usual_threshold"],
        "deal_breaker": row["deal_breaker"],
    }


def _finish(item: dict[str, Any]) -> dict[str, Any]:
    unique = {tuple(sorted(c.items())): c for c in item["citations"]}
    order = [
        "key",
        "source",
        "catalogue",
        "question",
        "stage",
        "stage_by_method",
        "level",
    ]
    order += ["wording", "threshold", "deal_breaker", "tenders", "citations"]
    item |= {
        "tenders": sorted(item["tenders"]),
        "citations": sorted(unique.values(), key=lambda c: (c["tender"], c["file"])),
        "stage": item.get("stage", "OTHER"),
        "level": item.get("level", "FIRM"),
    }
    return {name: item[name] for name in order if item.get(name) not in (None, {})}


def main(folder: Path) -> None:
    keys = catalogue_keys()
    items = sorted(merge(read(folder), keys), key=lambda i: i["key"])
    found = [i["key"] for i in items]
    if len(found) != len(set(found)) or set(keys) - {i["source"] for i in items}:
        sys.exit(
            "the checklists and the catalogue's rules.yaml do not match one to one"
        )
    result = {"tenders": tenders(), "items": items}
    text = yaml.safe_dump(
        result, sort_keys=False, allow_unicode=True, width=100, default_flow_style=None
    )
    if contact := CONTACT.search(text):
        sys.exit(f"looks like a contact detail: {contact.group()!r}")
    (FOLDER / "sample.yaml").write_text(HEADER + text, encoding="utf-8")
    print(f"{len(items)} items of {len(result['tenders'])} tenders")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
