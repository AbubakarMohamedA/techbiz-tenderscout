"""The points of real scoring tables against a calculation by hand (A35), with made-up answers.

The tables are the Mark & Score workbooks of six e-GP tenders (`EGP_PACK_DIR`, not in Git) and those
of T04 and T06 as the analyses give them. The points expected here were worked out from the words of
each criterion, not from the bot's output. Held-back tenders (tests/golden/split.json) are not used.
"""

from __future__ import annotations

from typing import Any

import pytest

from tenderscout.db.models import EvaluationCriterion, SourceCitation
from tenderscout.eligibility import Estimate, estimate
from tenderscout.eligibility.marking import Kind
from tenderscout.scoring import Basis
from tests.documents.store import MemoryStore
from tests.eligibility.asking import answer, in_days, profile
from tests.eligibility.scored import in_business, project
from tests.scoring.tenders import golden_tender
from tests.scoring.test_workbook import _read, _real, store

pytestmark = [pytest.mark.fr("FR-030"), pytest.mark.django_db]
__all__ = ["store"]  # the fixture

C, A, W = Kind.CERTAIN, Kind.ASSUMED, Kind.WAITING
# Code of the criterion -> what we get for: 9 years in business, 2 projects with both papers, ICTA
# grade 2, accounts of 3 years, and a project manager with a degree and 8 years.
BY_HAND: dict[str, dict[str, tuple[Kind, float]]] = {
    # A: three customer references are asked. The team lead needs a certification that no profile
    # names. B has a criterion 1.1 too.
    "T07": {"1.2": (C, 0), "4.1": (A, 5.6), "2.2": (A, 7), "5.1": (A, 7)},
    # 5 marks per contract; 5 per letter; 5 per report, of two; the manager has 5 years; 2.5 per
    # certificate. The credit terms, and the points per other person, are for a person.
    "T08": {
        "1": (C, 10), "2": (C, 10), "3": (W, 0), "4": (C, 10), "5": (A, 14), "6": (C, 10),
        "7": (W, 0), "8": (C, 5),
    },
    "T09": {"1": (W, 0), "2": (W, 0), "3": (W, 0), "4": (C, 1), "5": (A, 3.5), "6": (A, 5.6)},
    # 5 marks per project, of two.
    "T11": {"1": (W, 0), "3": (W, 0), "4": (C, 10), "5": (C, 1), "6": (A, 4.2), "7": (A, 3.5)},
    "T17": {"1": (W, 0), "2": (W, 0), "3": (C, 8), "4": (W, 0), "5": (W, 0), "6": (W, 0)},
    # Five implementations are asked.
    "T19": {"1A": (C, 0), "2": (A, 35), "3": (A, 14), "4": (A, 7)},
}  # fmt: skip


@pytest.fixture(autouse=True)
def _answers() -> None:
    in_business(9)
    for _ in range(2):
        project()
    answer("ICTA_ACCREDITATION", text_value="Grade 2", valid_until=in_days(300))
    answer("AUDITED_ACCOUNTS_YEARS", None, number_value=3)
    profile("PM-1", "Project Manager", years_experience=8)


def _marked(found: Estimate) -> dict[str, tuple[Kind, float]]:
    """The first criterion of each code."""
    marks: dict[str, tuple[Kind, float]] = {}
    for one in found.marks:
        marks.setdefault(one.item.code or "", (one.kind, float(one.marks)))
    return marks


@pytest.mark.parametrize("tid", BY_HAND)
def test_the_points_of_the_real_workbooks_are_those_worked_out_by_hand(
    tid: str, store: MemoryStore
) -> None:
    tender = _read(store, _real(tid))
    [found] = estimate(tender.id)
    marked = _marked(found)
    assert {code: marked[code] for code in BY_HAND[tid]} == BY_HAND[tid]
    cited = {one.item.citation_id for one in found.marks if one.item.citation_id}
    assert SourceCitation.objects.filter(pk__in=cited).count() == len(found.marks)


def _with_bands(tid: str, bands: dict[str, Any]) -> dict[str, tuple[Kind, float]]:
    """A PDF table as a reader gives it: with the points it publishes as bands."""
    tender = golden_tender(tid, Basis.MARKS)
    for code, steps in bands.items():
        rows = EvaluationCriterion.objects.filter(table__tender=tender.row, code=code)
        assert rows.update(bands=steps) == 1
    [found] = estimate(tender.id)
    return _marked(found)


def test_the_bands_of_t04_and_t06_give_the_points_worked_out_by_hand() -> None:
    years = {
        "10+ years": 5,
        "8-9 years": 4,
        "6-7 years": 3,
        "5 years": 2,
        "<5 years": 0,
    }
    similar = {"5+ projects": 10, "4 projects": 8, "3 projects": 6, "2 projects": 4}
    similar |= {"1 project": 2, "none": 0}
    t04 = _with_bands(
        "T04",
        {
            "P2-1(a)": [{"if": k, "marks": v} for k, v in years.items()],
            "P2-1(b)": [{"if": k, "marks": v} for k, v in similar.items()],
        },
    )
    assert (t04["P2-1(a)"], t04["P2-1(b)"], t04["P2-3A"]) == ((C, 4), (C, 4), (A, 7))
    t06 = _with_bands("T06", {"TS-1": [{"if": "each project", "marks": 5}]})
    assert (t06["TS-1"], t06["TS-2"]) == ((C, 10), (A, 7))
