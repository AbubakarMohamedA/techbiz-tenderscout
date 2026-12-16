"""`make evaluate LIVE=1` records the method label the documents give, so A31 can be measured."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from tenderscout.evaluation.live import LiveAnswers
from tests.evaluation.test_live import answer_mr4
from tests.extract.conftest import Script, ask_claude, claude_on, redis_client, script

pytestmark = [pytest.mark.fr("FR-021"), pytest.mark.django_db]
__all__ = ["ask_claude", "claude_on", "redis_client", "script"]


def test_a_live_answer_records_the_method_of_the_documents(
    tmp_path: Path, script: Script, ask_claude: Callable[[], int]
) -> None:
    text = tmp_path / "sources" / "T01" / "text"
    text.mkdir(parents=True)
    (text / "Tender_Document.pdf.txt").write_text(
        "=== PAGE 1 ===\nREQUEST FOR QUOTATION FOR WEB HOSTING\n"
        "=== PAGE 2 ===\nSECTION III - EVALUATION AND QUALIFICATION CRITERIA\n"
        "MR4 Copy of valid Tax Compliance Certificate\n",
        encoding="utf-8",
    )
    answer_mr4(script)
    recordings = tmp_path / "recordings"
    live = LiveAnswers(
        tmp_path / "sources", recordings, run_queue=ask_claude, pause_s=0
    )

    answer = live.answer("T01")

    assert answer.method_code == "RFQ"
    assert json.loads((recordings / "T01.json").read_text())["method_code"] == "RFQ"
