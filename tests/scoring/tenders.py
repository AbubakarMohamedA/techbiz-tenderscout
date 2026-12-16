"""The scoring tables of analysed tenders as a reader would give them, and how a test saves them.

T01, T02, T04, T06 and T09 come from the golden fixtures. T03 is held back from rule work
(tests/golden/README.md); FR-073 names it, so the two passages of its test are used here as a case."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path
from typing import Any

from tenderscout.db.models import DocChunk, EvaluationCriterion, EvaluationTable
from tenderscout.facts import Observation, Quote, SourceKind, save_facts
from tenderscout.scoring import Basis, Criterion, PassMark, ScoringTable, save_tables
from tests.facts.tenders import TenderInTest

GOLDEN = Path(__file__).resolve().parents[1] / "golden"
K = SourceKind

# T03, text of page 88 (list of contents) and page 158 (the evaluation section).
T03_TEXT = "1794907510252-"
T03_CONTENTS = (
    "16.4.1 Relevant Experience of the Firm - 15 Marks ..................... 76",
    "16.4.3 Solution Architecture and Technology - 15 Marks ................ 76",
    "16.4.7 Key Technical Personnel - 15 Marks ............................. 77",
)
T03_NOT_USED = (
    "Marks indicate relative importance only and shall not be used to rank Bids"
)
T03_PASS_FAIL = "3. Detailed Technical Responsiveness Pass/Fail"


def evaluation(tid: str) -> dict[str, Any]:
    """The evaluation part of a golden fixture (never of a held-back one)."""
    split = json.loads((GOLDEN / "split.json").read_text(encoding="utf-8"))
    assert tid in split["build"], f"{tid} is held back"
    path = GOLDEN / tid / "expected.json"
    found: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))["evaluation"]
    return found


class ScoredTender(TenderInTest):
    def criterion(self, text: str, marks: Any = None, **values: Any) -> Criterion:
        quote = self.quote("section-iii", f"{text} {marks}")
        points = None if marks is None else Decimal(str(marks))
        return Criterion(text, quote, max_marks=points, **values)

    def table(self, *marks: Any, **values: Any) -> ScoringTable:
        rows = [self.criterion(f"Criterion {i}", m) for i, m in enumerate(marks, 1)]
        return ScoringTable(tuple(rows), **values)

    def passes(self, value: Any, basis: Basis = Basis.SCORE, **more: Any) -> PassMark:
        quote = self.quote("section-iii", f"The pass mark is {value}")
        return PassMark(Decimal(str(value)), basis, quote, **more)

    def state(self, key: str, value: Any, source: SourceKind = K.SECTION_III) -> None:
        """One more fact, as the extractor or a portal adapter would save it."""
        quote = self.quote(f"{source}-{key}", f"{key} is {value}")
        save_facts(self.id, [Observation(key, source, value, quote=quote)])

    def save(self, *tables: ScoringTable, source: SourceKind = K.SECTION_III) -> bool:
        return save_tables(self.id, source, tables)

    def tables(self) -> list[Any]:
        rows = EvaluationTable.objects.filter(tender=self.row)
        return list(rows.order_by("lot_no", "component", "id"))

    def criteria(self, table: Any) -> list[Any]:
        return list(EvaluationCriterion.objects.filter(table=table).order_by("id"))


def golden_tender(tid: str, basis: Basis) -> ScoredTender:
    """The tender with its tables saved, as the extractor should read them."""
    tender, said = ScoredTender(), evaluation(tid)
    value = said["technical_pass_mark"]["value"]
    per_lot = isinstance(value, dict)
    groups: dict[str, list[Criterion]] = defaultdict(list)
    for row in said["criteria"]:
        if row["max_points"] is None:
            continue  # pass or fail, not part of the table
        lot = re.match(r"L(\d)-", row["code"])
        marks = Decimal(str(row["max_points"]))
        if tid == "T01" and row["code"].startswith("L1-M"):
            marks = marks * 30 / 50  # published as 50 marks that count for 30
        groups[lot[1] if lot else "ALL"].append(
            tender.criterion(row["criterion"], marks, code=row["code"])
        )
    tables: Sequence[ScoringTable] = [
        ScoringTable(
            tuple(rows),
            lot_no=lot,
            pass_mark=tender.passes(value[lot] if per_lot else value, basis),
        )
        for lot, rows in sorted(groups.items())
    ]
    assert tender.save(*tables)
    tender.state("evaluation_method", said["method"])
    if said["weights"]:
        for part in ("technical", "financial"):
            tender.state(f"weight_{part}", said["weights"]["value"][part])
    return tender


def t03() -> tuple[ScoredTender, list[Criterion], ScoringTable, Quote]:
    """The tender; the marks of its list of contents; its pass/fail table; the passage that says
    that the marks are not used."""
    tender = ScoredTender()
    document = tender.document(T03_TEXT)
    for page, text in ((88, "\n".join(T03_CONTENTS)), (158, T03_NOT_USED)):
        DocChunk.objects.create(
            document=document, page_from=page, page_to=page, text=text
        )
    listed = []
    for line in T03_CONTENTS:
        entry = line.split(" ...")[0]  # a reader leaves the dots out
        listed.append(
            Criterion(entry, Quote(document.pk, entry, 88), max_marks=Decimal(15))
        )
    item = Criterion(
        "Detailed Technical Responsiveness", tender.quote(T03_TEXT, T03_PASS_FAIL, 158)
    )
    return (
        tender,
        listed,
        ScoringTable((item,), all_items=True),
        Quote(document.pk, T03_NOT_USED, 158),
    )
