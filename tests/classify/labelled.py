"""Measuring the classifier on labelled titles (blueprint §9.4, go-live check A2).

The person's set is `tests/golden/classifier_titles.json`, in the form of
`tests/fixtures/classifier/titles.json`: at least 100 software and 100 other titles, `labelled_by`
a role. It does not exist yet.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from django.conf import settings

from tenderscout.classify.decisions import Step, ask
from tenderscout.classify.rules import candidate
from tenderscout.db.models import Tender
from tests.classify.tenders import recorded

TESTS = Path(__file__).resolve().parents[1]
RECORDED = TESTS / "fixtures" / "classifier" / "titles.json"
BY_A_PERSON = TESTS / "golden" / "classifier_titles.json"
RECALL, PRECISION = 0.95, 0.80  # A2
EACH_KIND = 100  # §9.4


class Labelled(NamedTuple):
    source: str
    title: str
    is_software: bool


@dataclass(frozen=True)
class Measured:
    recall: float
    precision: float
    missed: tuple[str, ...]
    wrongly_accepted: tuple[str, ...]


def load(path: Path) -> list[Labelled]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [Labelled(**row) for row in data["titles"]]


def load_by_a_person(path: Path = BY_A_PERSON) -> list[Labelled]:
    """The set that A2 needs. Raises ValueError when it cannot prove anything."""
    if not path.is_file():
        raise ValueError(f"A2 needs 200 titles labelled by a person: {path}")
    by = json.loads(path.read_text(encoding="utf-8"))["labelled_by"]
    if not by or by == "MACHINE":
        raise ValueError("A2 needs labels made by a person")
    rows = load(path)
    software = sum(row.is_software for row in rows)
    if min(software, len(rows) - software) < EACH_KIND:
        raise ValueError(f"A2 needs {EACH_KIND} software and {EACH_KIND} other titles")
    return rows


def score(rows: Sequence[Labelled], accepted: set[str]) -> Measured:
    software = {r.title for r in rows if r.is_software}
    hits = software & accepted
    return Measured(
        recall=len(hits) / len(software),
        precision=len(hits) / len(accepted) if accepted else 0.0,
        missed=tuple(sorted(software - accepted)),
        wrongly_accepted=tuple(sorted(accepted - software)),
    )


def by_rules(rows: Sequence[Labelled]) -> set[str]:
    """The titles that the keyword stage sends on."""
    keywords = settings.TENDERSCOUT_CONFIG.keywords
    return {r.title for r in rows if candidate(keywords, r.title)}


def classify(rows: Sequence[Labelled], run_claude: Callable[[], int]) -> set[str]:
    """Both stages, as in a nightly run: the titles that are accepted as software."""
    tenders = {r.title: recorded(r.title, n) for n, r in enumerate(rows, 1)}
    waiting = [t for t in tenders.values() if ask(t.pk) is Step.WAITING]
    run_claude()
    for tender in waiting:
        ask(tender.pk)
    return set(Tender.objects.filter(is_software=True).values_list("title", flat=True))
