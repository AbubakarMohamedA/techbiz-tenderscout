"""e-GP's Mark & Score workbook: the eight real ones, and small ones made here with their layout.

The real workbooks are third-party documents outside Git. `EGP_PACK_DIR` names the folder; if it is
missing these tests fail, and only an explicit `none` skips them (CI)."""

from __future__ import annotations

import hashlib
import os
import zipfile
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from tenderscout.db.models import AuditLog, SourceCitation, Tender
from tenderscout.documents import process
from tenderscout.documents.errors import DocumentError
from tenderscout.documents.forms import MARK_SCORE
from tenderscout.documents.process import process_document
from tenderscout.scoring import check_bid, save_workbook, threshold, workbook
from tenderscout.tasks import process as tasks
from tests.db.factories import make_document
from tests.documents import egp
from tests.documents.store import MemoryStore
from tests.scoring.tenders import ScoredTender

pytestmark = [pytest.mark.fr("FR-073"), pytest.mark.django_db]
ROOT = Path(__file__).resolve().parents[2]

# BOT-REQUIREMENTS-DELTA.md section 5.3: marks, score and pass mark of each table, and the minimum of
# each criterion. Where 5.3 only says that there are minimums, they were read in the sheet by eye.
T07_A = "7 7 10.5 7 7 6 6 2 7 7 3.5"
T07_B = "7 8.4 9.1 7 7 5.6 4.9 7 7 3.5 3.5"
REAL: dict[str, tuple[str, list[tuple[int, int, int, str]]]] = {
    "T07": ("34850", [(100, 100, 70, T07_A), (100, 100, 70, T07_B)]),
    "T08": ("37619", [(100, 100, 70, "10.5 10.5 7 7 14 7 7 7")]),
    "T09": ("38536", [(50, 100, 80, "19 19 16 5 8 13")]),
    "T10": ("38714", [(50, 100, 80, "16 16 10 15 5 10 8")]),
    "T11": ("38719", [(50, 100, 80, "16 16 10 16 5 9 8")]),
    "T17": ("39571", [(100, 100, 80, "16 19.2 16 10.4 9.6 6.39 2.41")]),
    "T19": ("40087", [(100, 100, 70, "7 7 35 14 7")]),
    "T21": ("40627", [(100, 100, 70, "28 10.5 7 17.5 7")]),
}


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> MemoryStore:
    fake = MemoryStore()
    for module in (process, workbook):
        monkeypatch.setattr(module, "object_store_from_settings", lambda: fake)
    return fake


def _document(
    store: MemoryStore, tender: ScoredTender, data: bytes, **more: Any
) -> int:
    sha = hashlib.sha256(data).hexdigest()
    store.files[sha] = data
    values = {"origin": "EGP_GENERATED", "form_id": MARK_SCORE} | more
    row = make_document(tender.row, storage_key=sha, sha256=sha, **values)
    return int(row.pk)


def _real(tid: str) -> bytes:
    setting = os.environ.get("EGP_PACK_DIR", "")
    if setting == "none":
        pytest.skip("REAL WORKBOOKS NOT CHECKED: EGP_PACK_DIR=none (no copy here)")
    folder = Path(setting) if setting else ROOT / "data" / "egp-packs"
    found = sorted(folder.glob(f"{REAL[tid][0]}_*.zip"))
    assert len(found) == 1, f"{tid}: point EGP_PACK_DIR at the e-GP zips (README §3)"
    with zipfile.ZipFile(found[0]) as pack:
        return pack.read(egp.SCORES)


def _read(store: MemoryStore, data: bytes) -> ScoredTender:
    tender = ScoredTender()
    tasks.document.run(_document(store, tender, data))
    return tender


@pytest.mark.parametrize("tid", REAL)
def test_the_eight_real_workbooks_have_the_totals_and_minimums_of_section_5_3(
    tid: str, store: MemoryStore
) -> None:
    tender = _read(store, _real(tid))
    tables = tender.tables()
    expected = REAL[tid][1]
    assert len(tables) == len(expected)
    for table, (marks, score, passes, minimums) in zip(tables, expected, strict=True):
        assert (table.marks_total, table.score_total) == (marks, score)
        assert (table.pass_value, table.pass_basis) == (passes, "SCORE")
        rows = tender.criteria(table)
        assert [c.min_score for c in rows] == [Decimal(m) for m in minimums.split()]
        assert sum(c.max_marks for c in rows) == marks
        assert all(len(c.criterion) > 5 and c.code for c in rows)
    cited = SourceCitation.objects.filter(criterion__table__tender=tender.row)
    assert cited.count() == sum(len(tender.criteria(t)) for t in tables)
    assert set(cited.values_list("match", flat=True)) == {"EXACT"}


def test_t10_has_50_marks_a_score_of_100_and_passes_at_80_which_is_40_marks(
    store: MemoryStore,
) -> None:
    [table] = _read(store, _real("T10")).tables()
    limit = threshold(table)
    assert limit is not None
    assert (table.marks_total, table.score_total) == (50, 100)
    assert (table.pass_value, table.pass_basis) == (80, "SCORE")
    assert [limit.score, limit.marks] == [80, 40]


def test_t07_gives_two_tables_each_with_its_own_pass_mark_of_70(
    store: MemoryStore,
) -> None:
    tender = _read(store, _real("T07"))
    tables = tender.tables()
    assert [(t.component, t.pass_value) for t in tables] == [("A", 70), ("B", 70)]
    assert Tender.objects.get(pk=tender.id).passmark == 70
    assert tender.chosen("marks_total").value == 200
    codes = [c.code for c in tender.criteria(tables[0])]
    assert codes[:4] == ["1.1", "1.2", "2.1", "2.2"]
    # Full marks in A do not help a weak B.
    marks = {
        c.pk: c.max_marks if t.component == "A" else c.max_marks / 2
        for t in tables
        for c in tender.criteria(t)
    }
    result = check_bid(tender.id, marks)
    assert {s.component for s in result.shortfalls} == {"B"}


HEAD = {"C10": "Marks", "D10": "Score", "E10": "Minimum Score", "F10": "S/No"}


def _scores(rows: list[dict[str, Any]], total: str = "50.0", **more: Any) -> bytes:
    """A workbook with one form. Each row gives its cells by column."""
    cells: dict[str, Any] = {"B1": "TECHNICAL FORM", "B6": "TECHNICAL FORM", **HEAD}
    cells |= {"G10": "REQUIREMENT", "H10": "MAX MARKS", "I10": "BIDDERS RESPONSE"}
    for number, row in enumerate(rows, 11):
        cells |= {f"{column}{number}": value for column, value in row.items()}
    summary = {"B1": "Mark & Score", "B4": "Form Name", "C4": "Marks", "D4": "Score"}
    summary |= {"E4": "Minimum Score", "B7": "Total", "C7": total, "D7": "100.0"}
    return egp.sheets({"Sheet0": summary, "FORM": cells | more})


ROW = {"C": "20.0", "D": "40.0", "E": "32.0", "F": "1A. ", "G": "EXPERIENCE", "H": "20"}
ROW_2 = {"C": "30.0", "D": "60.0", "E": "0", "F": "-", "G": "STAFF", "I": "Small Text"}
TOTAL = {"B": "Total", "C": "50.0", "D": "100.0", "E": "80.0"}


def test_only_the_tenders_own_words_are_the_criterion(store: MemoryStore) -> None:
    tender = _read(store, _scores([ROW, ROW_2, TOTAL]))
    [table] = tender.tables()
    assert table.component is None
    found = [
        (c.code, c.criterion, c.max_marks, c.min_score) for c in tender.criteria(table)
    ]
    assert found == [("1A", "EXPERIENCE", 20, 32), (None, "STAFF", 30, None)]


@pytest.mark.parametrize(
    ("rows", "total"),
    [
        ([ROW, TOTAL], "50.0"),  # the criteria do not add up
        ([ROW, ROW_2, TOTAL], "70.0"),  # not what the summary says
        ([ROW, ROW_2], "50.0"),  # cut off before its total
        ([ROW | {"C": "many"}, ROW_2, TOTAL], "50.0"),
    ],
)
def test_a_workbook_that_contradicts_itself_is_not_used(
    store: MemoryStore, rows: list[dict[str, Any]], total: str
) -> None:
    tender = ScoredTender()
    document = _document(store, tender, _scores(rows, total))
    process_document(document)
    with pytest.raises(DocumentError):
        save_workbook(document)
    assert tender.tables() == []
    details = AuditLog.objects.latest("id").details
    assert details is not None
    assert details["outcome"] == "DocumentError"
    tasks.document.run(document)  # the worker goes on


def test_a_workbook_without_a_table_gives_none(store: MemoryStore) -> None:
    tender = _read(store, egp.sheets({"Sheet0": {"B1": "Mark & Score"}}))
    assert tender.tables() == []
    assert tender.facts("marks_total") == []


def test_other_documents_are_left_alone(store: MemoryStore) -> None:
    tender = ScoredTender()
    data = _scores([ROW, ROW_2, TOTAL])
    assert not save_workbook(_document(store, tender, data, form_id="TECH_EVAL"))
    assert tender.tables() == []


def test_tables_with_different_names_keep_them(store: MemoryStore) -> None:
    second = {"B20": "HARDWARE", "C22": "Marks", "D22": "Score", "E22": "Minimum Score"}
    second |= {"F22": "S/No", "G22": "REQUIREMENT", "C23": "50", "D23": "100"}
    second |= {"E23": "70", "F23": "1", "G23": "SERVERS", "B24": "Total"}
    second |= {"C24": "50", "D24": "100", "E24": "70"}
    tender = _read(store, _scores([ROW, ROW_2, TOTAL], "100.0", **second))
    assert [(t.component, t.pass_value) for t in tender.tables()] == [
        ("HARDWARE", 70),
        ("TECHNICAL FORM", 80),
    ]
