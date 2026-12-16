"""The live source of `make evaluate LIVE=1`: the extractor reads a golden tender's source texts
(FR-020). Claude is the fake one here; `make evaluate LIVE=1` uses the real one."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from tenderscout.db.models import DocChunk, Document, Tender
from tenderscout.evaluation.answers import AnswerError, NoAnswerError, parse_answer
from tenderscout.evaluation.checks import go_live
from tenderscout.evaluation.harness import evaluate
from tenderscout.evaluation.live import LiveAnswers, golden_tender
from tenderscout.evaluation.model import Fixture
from tests.extract.conftest import Script, ask_claude, claude_on, redis_client, script
from tests.llm.fake_client import Call

pytestmark = [pytest.mark.fr("FR-020"), pytest.mark.django_db]
__all__ = ["ask_claude", "claude_on", "redis_client", "script"]

MAIN = "Tender_Document.pdf.txt"
MR4 = "MR4 Copy of valid Tax Compliance Certificate"


@pytest.fixture
def sources(tmp_path: Path) -> Path:
    text = tmp_path / "sources" / "T01" / "text"
    text.mkdir(parents=True)
    (text / MAIN).write_text(
        "=== PAGE 1 ===\nINVITATION TO TENDER\nThe entity invites tenders.\n"
        "=== PAGE 2 ===\nSECTION III - EVALUATION AND QUALIFICATION CRITERIA\n"
        f"Mandatory requirements\n{MR4}\n",
        encoding="utf-8",
    )
    (text / "Mark_Score.xlsx.txt").write_text(
        "=== SHEET Technical ===\n| Criterion | Marks |\n| Experience | 20 |\n",
        encoding="utf-8",
    )
    return tmp_path / "sources"


def answer_mr4(script: Script) -> None:
    def extract(call: Call) -> list[dict[str, Any]]:
        chunk = int(call.user.split('<chunk id="')[1].split('"')[0])
        chunks = DocChunk.objects.filter(text__contains="MR4").values_list(
            "pk", flat=True
        )
        chunk = next(iter(chunks), chunk)
        return [
            {
                "stage": "MANDATORY",
                "code": "MR4",
                "requirement_type": "TAX_COMPLIANCE",
                "text": "Valid tax compliance certificate",
                "normalised": {},
                "is_pass_fail": True,
                "max_score": None,
                "lot_no": "ALL",
                "chunk": chunk,
                "page": 2,
                "snippet": MR4,
                "confidence": 0.95,
            }
        ]

    script.extract = extract


def test_a_golden_tender_is_loaded_once_from_its_texts(sources: Path) -> None:
    tender_id = golden_tender("T01", sources)

    assert (
        golden_tender("T01", sources) == tender_id
    )  # the same rows: answers are re-used
    assert Tender.objects.count() == 1
    documents = Document.objects.filter(tender_id=tender_id).order_by("title")
    assert [d.title for d in documents] == ["Mark_Score.xlsx.txt", MAIN]
    pages = DocChunk.objects.filter(document__title=MAIN, text__contains="MR4")
    assert [(c.page_from, c.page_to) for c in pages] == [(2, 2)]
    sheet = DocChunk.objects.get(document__title="Mark_Score.xlsx.txt")
    assert sheet.section == "Technical"


def test_a_live_answer_is_extracted_and_recorded(
    sources: Path, tmp_path: Path, script: Script, ask_claude: Callable[[], int]
) -> None:
    answer_mr4(script)
    recordings = tmp_path / "recordings"
    live = LiveAnswers(sources, recordings, run_queue=ask_claude, pause_s=0)

    answer = live.answer("T01")

    [requirement] = answer.requirements
    assert requirement.citation is not None
    assert (requirement.citation.file, requirement.citation.page) == (MAIN, 2)
    assert requirement.requirement_type == "TAX_COMPLIANCE"
    assert (answer.method_code, answer.is_software) == (
        None,
        None,
    )  # not FR-020's to say
    recorded = json.loads((recordings / "T01.json").read_text(encoding="utf-8"))
    assert parse_answer("T01", recorded) == answer


def test_only_the_named_tenders_are_asked_the_others_are_read(
    sources: Path, tmp_path: Path, script: Script, ask_claude: Callable[[], int]
) -> None:
    live = LiveAnswers(
        sources, tmp_path, tenders={"T08"}, run_queue=ask_claude, pause_s=0
    )

    with pytest.raises(NoAnswerError):
        live.answer("T01")
    assert Tender.objects.count() == 0


def test_a_tender_that_does_not_finish_is_an_error(
    sources: Path, tmp_path: Path, script: Script
) -> None:
    live = LiveAnswers(sources, tmp_path, run_queue=lambda: 0, pause_s=0, rounds=3)

    with pytest.raises(AnswerError, match="T01: extraction not finished"):
        live.answer("T01")


def test_a_failed_extraction_is_an_error(
    sources: Path,
    tmp_path: Path,
    script: Script,
    ask_claude: Callable[[], int],
    fake_llm: Any,
) -> None:
    fake_llm.default = "not JSON"
    live = LiveAnswers(sources, tmp_path, run_queue=ask_claude, pause_s=0)

    with pytest.raises(AnswerError, match="T01: extraction failed"):
        live.answer("T01")


def test_the_offline_evaluation_does_not_need_django() -> None:
    """`make evaluate` without LIVE runs where no database or Claude setting exists."""
    env = {k: v for k, v in os.environ.items() if k != "DJANGO_SETTINGS_MODULE"}
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2] / "src")
    code = (
        "import tenderscout.evaluation.__main__, sys; sys.exit('django' in sys.modules)"
    )
    done = subprocess.run(  # noqa: S603 - fixed program and arguments
        [sys.executable, "-c", code], env=env, check=False
    )
    assert done.returncode == 0


def test_a_missing_source_folder_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(AnswerError, match="no source texts for T02"):
        golden_tender("T02", tmp_path)


def test_an_answer_without_method_counts_as_a_wrong_label(
    by_tid: dict[str, Fixture],
) -> None:
    fixture = replace(by_tid["T01"], method_code="OPEN", is_software=True)
    answer = parse_answer(
        "T01",
        {"tid": "T01", "method_code": None, "is_software": None, "requirements": []},
    )

    class One:
        def answer(self, tid: str) -> Any:
            return answer

    checks = {c.check: c for c in go_live(evaluate([fixture], One(), None))}
    assert checks["A31"].value == "0% of method labels right"
    assert checks["A2"].value.startswith("recall 0%")
