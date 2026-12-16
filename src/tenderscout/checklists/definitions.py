"""The data file of the checklists: `sample.yaml`, the items of the 21 analysed tenders and which
tenders ask for each (made by `tools/checklist_sample.py`)."""

from __future__ import annotations

from functools import cache
from pathlib import Path

import yaml

from common.app_config_models import Frozen
from tenderscout.catalogue.definitions import SampleCitation, SampleTender

FOLDER = Path(__file__).parent


class SampleItem(Frozen):
    key: str
    source: str  # the item key of the synthesis
    catalogue: bool  # the catalogue's rules recognise it in learned tenders
    question: str
    stage: str
    stage_by_method: dict[str, str] = {}
    level: str
    wording: str | None = None
    threshold: str | None = None
    deal_breaker: bool = False
    tenders: list[str]
    citations: list[SampleCitation] = []


class Definitions(Frozen):
    tenders: dict[str, SampleTender]
    items: list[SampleItem]


@cache
def definitions() -> Definitions:
    data = yaml.safe_load((FOLDER / "sample.yaml").read_text(encoding="utf-8"))
    return Definitions(**data)
