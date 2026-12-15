"""Loads `tests/golden/<TID>/expected.json`: checks it against the schema and normalises it.

Seven tenders are held back (blueprint §8.3.3). The loaders refuse them unless the caller says
`include_held_back=True`, which only an evaluation may do: work on prompts, patterns and rules
uses the default and never sees them.
"""

from __future__ import annotations

import datetime as dt
import json
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from tenderscout.evaluation.model import (
    Citation,
    Fixture,
    FixtureError,
    HeldBackError,
    Requirement,
)
from tenderscout.evaluation.normalise import canonical_type, method_code, pass_marks

EXPECTED = "expected.json"
SCHEMA = "schema.json"
SPLIT = "split.json"


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise FixtureError(f"{path.parent.name}/{path.name}: {error}") from error


def load_split(root: Path) -> dict[str, bool]:
    """Tender -> held back, for every tender of the golden set, in order."""
    split = read_json(root / SPLIT)
    groups = {tid: False for tid in split["build"]}
    groups |= {tid: True for tid in split["held_back"]}
    return dict(sorted(groups.items()))


def load_fixtures(
    root: Path, *, include_held_back: bool = False
) -> tuple[Fixture, ...]:
    return tuple(
        load_fixture(root, tid, include_held_back=include_held_back)
        for tid, held_back in load_split(root).items()
        if include_held_back or not held_back
    )


def load_fixture(root: Path, tid: str, *, include_held_back: bool = False) -> Fixture:
    split = load_split(root)
    if tid not in split:
        raise FixtureError(f"{tid} is not in {SPLIT}")
    if split[tid] and not include_held_back:
        raise HeldBackError(
            f"{tid} is held back for evaluation: do not use it for prompts or rules"
        )
    data = read_json(root / tid / EXPECTED)
    _check_schema(tid, data, root / SCHEMA)
    if data["tid"] != tid:
        raise FixtureError(f"folder {tid} holds the fixture of {data['tid']}")
    return _fixture(data, held_back=split[tid])


@lru_cache(maxsize=4)
def _validator(schema: str) -> Draft202012Validator:
    return Draft202012Validator(json.loads(schema))


def _check_schema(tid: str, data: Any, schema: Path) -> None:
    validator = _validator(json.dumps(read_json(schema)))
    errors = [
        f"{'/'.join(map(str, e.absolute_path)) or '$'}: {e.message[:200]}"
        for e in validator.iter_errors(data)
    ]
    if errors:
        raise FixtureError(f"{tid} does not match {SCHEMA}: " + "; ".join(errors[:10]))


def _fixture(data: dict[str, Any], *, held_back: bool) -> Fixture:
    verified_by, verified_on = _check_by_a_person(data)
    return Fixture(
        tid=data["tid"],
        held_back=held_back,
        verified_by=verified_by,
        verified_on=verified_on,
        method_code=method_code(data["identity"]["method"]),
        is_software=data["build_verdict"]["is_software_development"],
        pass_marks=pass_marks(data["evaluation"]),
        requirements=tuple(_requirement(item) for item in data["requirements"]),
        document={k: v for k, v in data.items() if k != "bot_implications"},
    )


def _check_by_a_person(data: Mapping[str, Any]) -> tuple[str | None, dt.date | None]:
    by, on = data["verified_by"], data["verified_on"]
    if by is None and on is None:
        return None, None
    try:
        if not isinstance(by, str) or not by.strip():
            raise ValueError("no name")
        return by, dt.date.fromisoformat(on)
    except (TypeError, ValueError) as error:
        raise FixtureError(
            f"{data['tid']}: verified_by and verified_on go together, and verified_on"
            " is a date (YYYY-MM-DD)"
        ) from error


def _requirement(item: Mapping[str, Any]) -> Requirement:
    name, label = canonical_type(
        item["stage"], item["requirement_type"], item["normalised"]
    )
    cite = item["cite"]
    return Requirement(
        stage=item["stage"],
        code=item["code"],
        requirement_type=name,
        type_label=label,
        text=item["text"],
        normalised=item["normalised"],
        lot_no=item["lot_no"],
        citation=Citation(
            cite["file"], cite["page"], cite["snippet"], cite.get("sheet")
        ),
    )
