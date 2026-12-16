"""A tender with processed documents, and a fake Claude that answers the extractor's passes."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from redis import Redis

from tenderscout.db.models import DocChunk, Requirement, SourceCitation
from tenderscout.llm import runner
from tests.db.factories import make_document, make_tender
from tests.llm.conftest import LlmEnv
from tests.llm.fake_client import Call, FakeClaude
from tests.scheduling.conftest import redis_client

__all__ = ["redis_client"]

TAX = "MR4 Copy of valid Tax Compliance Certificate"
SECURITY = (
    "MR6 Tender security of Kshs. 150,000 valid for one hundred and twenty (120) days"
)
EXPERIENCE = (
    "TR2 At least three (3) similar assignments in the last five (5) years, each of"
    " value not less than KES 5M"
)


class TenderInTest:
    """A tender whose documents were processed: one `doc_chunk` per call of `chunk`."""

    def __init__(self) -> None:
        self.row = make_tender()
        self.id: int = self.row.pk
        self._documents: dict[str, Any] = {}

    def document(self, title: str, **values: Any) -> Any:
        if title not in self._documents:
            sha = f"{self.id:032x}{len(self._documents):032x}"
            self._documents[title] = make_document(
                self.row, title=title, sha256=sha, **values
            )
        return self._documents[title]

    def chunk(
        self,
        text: str,
        *,
        page: int = 1,
        page_to: int | None = None,
        section: str | None = "Section III - Evaluation and Qualification Criteria",
        title: str = "Tender_Document.pdf",
    ) -> int:
        row = DocChunk.objects.create(
            document=self.document(title),
            section=section,
            page_from=page,
            page_to=page_to or page,
            text=text,
        )
        return int(row.pk)

    def requirements(self) -> list[Any]:
        return list(Requirement.objects.filter(tender=self.row).order_by("id"))

    def citation(self, requirement: Any) -> Any:
        return SourceCitation.objects.get(requirement=requirement)


def item(chunk: int, snippet: str, **values: Any) -> dict[str, Any]:
    """One requirement as Claude gives it."""
    return {
        "stage": "MANDATORY",
        "code": snippet.split()[0],
        "requirement_type": "OTHER_MANDATORY",
        "text": snippet,
        "normalised": {},
        "is_pass_fail": True,
        "max_score": None,
        "lot_no": "ALL",
        "chunk": chunk,
        "page": 1,
        "snippet": snippet,
        "confidence": 0.9,
    } | values


type Items = list[dict[str, Any]]


class Script:
    """What the fake Claude answers to each pass; every call is kept in `fake.calls`."""

    def __init__(self, fake: FakeClaude) -> None:
        self.extract: Items | Callable[[Call], Items] = []
        self.missed: Items = []
        fake.default = self._answer

    def _answer(self, call: Call) -> str:
        import json

        if call.task == "MISSED_ITEMS":
            return json.dumps({"requirements": self.missed})
        items = self.extract(call) if callable(self.extract) else self.extract
        return json.dumps({"requirements": items})


@pytest.fixture
def claude_on(settings: Any, redis_client: Redis) -> LlmEnv:
    change = LlmEnv(settings)
    change(production_mode="full", min_seconds_between_tasks=0)
    return change


@pytest.fixture
def ask_claude(claude_on: LlmEnv) -> Callable[[], int]:
    """Run the waiting Claude tasks, as the LLM worker does."""
    return runner.drain


@pytest.fixture
def script(fake_llm: FakeClaude) -> Script:
    return Script(fake_llm)


@pytest.fixture
def tender(db: None) -> TenderInTest:
    return TenderInTest()


GOLDEN = Path(__file__).resolve().parents[1] / "golden"
RECORDINGS = GOLDEN / "recordings"


@pytest.fixture
def verified_sample() -> Any:
    """The bot's recorded answers measured on the fixtures that a person checked (§8.3.3)."""
    from tenderscout.evaluation.answers import RecordedAnswers
    from tenderscout.evaluation.fixtures import load_fixtures
    from tenderscout.evaluation.harness import evaluate

    fixtures = load_fixtures(GOLDEN, include_held_back=True)
    checked = [f for f in fixtures if f.checked]
    return evaluate(checked, RecordedAnswers(RECORDINGS), None)
