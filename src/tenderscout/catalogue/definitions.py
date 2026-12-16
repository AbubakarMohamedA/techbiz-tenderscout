"""The two data files of the catalogue: `sample.yaml` (the items and what the 21 analysed tenders
ask for) and `rules.yaml` (how a requirement finds its item)."""

from __future__ import annotations

import re
from functools import cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import model_validator

from common.app_config_models import Frozen

FOLDER = Path(__file__).parent


class SampleTender(Frozen):
    reference: str
    egp_id: str | None
    method: str
    entity_type: str
    checked: bool  # by a person (§8.3.3)


class SampleCitation(Frozen):
    tender: str
    file: str
    page: int | None = None
    sheet: str | None = None


class Item(Frozen):
    key: str
    item: str
    kind: str | None = None
    stage: str
    level: str = "FIRM"
    answered_by: str = "REGISTER"
    answer_key: str | None
    typical_threshold: str | None = None
    issuing_body: str | None = None
    validity: str | None = None
    lead_time: str | None = None
    official_sources: list[str] = []
    knockout: bool
    tenders: list[str] = []
    citations: list[SampleCitation] = []


class Rule(Frozen):
    sample: str
    types: frozenset[str] = frozenset()
    also: frozenset[str] = frozenset()
    wording: list[re.Pattern[str]] = []
    unless: list[re.Pattern[str]] = []
    role: re.Pattern[str] | None = None
    certificates: list[str] = []

    @model_validator(mode="before")
    @classmethod
    def _any_case(cls, data: dict[str, Any]) -> dict[str, Any]:
        compiled = {
            name: [re.compile(p, re.IGNORECASE) for p in data.get(name, [])]
            for name in ("wording", "unless")
        }
        role = data.get("role")
        return data | compiled | {"role": role and re.compile(role, re.IGNORECASE)}


class Definitions(Frozen):
    tenders: dict[str, SampleTender]
    items: list[Item]
    rules: dict[str, Rule]
    not_in_catalogue: frozenset[str]
    broad: frozenset[str]

    @model_validator(mode="after")
    def _same_keys(self) -> Definitions:
        if differing := set(self.rules) ^ {item.key for item in self.items}:
            raise ValueError(f"in one file only: {', '.join(sorted(differing))}")
        return self


@cache
def definitions() -> Definitions:
    sample, rules = (
        yaml.safe_load((FOLDER / name).read_text(encoding="utf-8"))
        for name in ("sample.yaml", "rules.yaml")
    )
    return Definitions(**sample, rules=rules.pop("items"), **rules)
