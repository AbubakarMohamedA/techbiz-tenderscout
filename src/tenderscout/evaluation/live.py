"""The live source of `make evaluate LIVE=1` (FR-020): the bot's own extractor reads a golden
tender's source texts, through the Claude queue, and the answer is recorded with the method label
that the documents give (FR-021).

Each tender becomes a `tender` row (`tender_ref` GOLDEN-<TID>) with one `document` per source text
and chunks cut as for a processed document (FR-019). The rows stay, so a second run sends the same
input and the queue gives back the saved answers: only a changed prompt or text asks Claude again.
Only the tenders named in `tenders` are asked; the others are read from the recordings.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections.abc import Callable, Collection
from pathlib import Path
from typing import Any

from django.db import transaction

from tenderscout.db.models import DocChunk, Document, Requirement, Tender
from tenderscout.documents.chunks import make_chunks
from tenderscout.documents.sections import find_sections
from tenderscout.documents.text import Page
from tenderscout.evaluation.answers import (
    Answer,
    AnswerError,
    RecordedAnswers,
    parse_answer,
)
from tenderscout.extract import advance
from tenderscout.llm import runner
from tenderscout.llm.queue import Priority
from tenderscout.methods import label_tender

_MARK = re.compile(r"^=== (PAGE (\d+)(?: \(OCR\))?|SHEET (.*)) ===$", re.MULTILINE)
PAUSE_S = 30
ROUNDS = 480  # with the pause and the worker's turns: several hours at most


def golden_tender(tid: str, sources: Path) -> int:
    """The tender row of a golden fixture, made from its source texts the first time."""
    folder = sources / tid / "text"
    if not re.fullmatch(r"T\d\d", tid) or not folder.is_dir():
        raise AnswerError(f"no source texts for {tid} in {sources}")
    with transaction.atomic():
        tender, _ = Tender.objects.get_or_create(
            tender_ref=f"GOLDEN-{tid}",
            defaults={"title": f"Golden fixture {tid}", "status": "CLOSED"},
        )
        for path in sorted(folder.glob("*.txt")):
            _document(tender, tid, path)
    return int(tender.pk)


def _document(tender: Tender, tid: str, path: Path) -> None:
    data = path.read_bytes()
    document, created = Document.objects.get_or_create(
        tender=tender,
        sha256=hashlib.sha256(data).hexdigest(),
        defaults={
            "title": path.name,
            "storage_key": f"golden/{tid}/{path.name}",
            "mime_type": "text/plain",
        },
    )
    if not created:
        return
    pages = read_pages(data.decode("utf-8"))
    document.pages = len(pages)
    document.save(update_fields=["pages"])
    DocChunk.objects.bulk_create(
        DocChunk(
            document=document,
            section=chunk.section,
            page_from=chunk.page_from,
            page_to=chunk.page_to,
            text=chunk.text,
        )
        for chunk in make_chunks(find_sections(pages))
    )


def read_pages(text: str) -> list[Page]:
    """Pages of a converted text: `=== PAGE n ===` for PDFs, `=== SHEET name ===` for sheets."""
    parts = _MARK.split(text)
    if len(parts) == 1:
        return [Page(1, text)]
    pages: list[Page] = []
    for index in range(1, len(parts), 4):
        number, sheet, body = parts[index + 1], parts[index + 2], parts[index + 3]
        if sheet is not None:
            pages.append(Page(len(pages) + 1, body.strip("\n"), title=sheet))
        else:
            pages.append(Page(int(number), body.strip("\n")))
    return pages


class LiveAnswers:
    def __init__(  # noqa: PLR0913 (all by name but the folders)
        self,
        sources: Path,
        recordings: Path,
        *,
        tenders: Collection[str] | None = None,
        run_queue: Callable[[], int] = runner.drain,
        pause_s: float = PAUSE_S,
        rounds: int = ROUNDS,
    ) -> None:
        self._sources, self._recordings = sources, recordings
        self._tenders = None if tenders is None else frozenset(tenders)
        self._run_queue, self._pause_s, self._rounds = run_queue, pause_s, rounds

    def answer(self, tid: str) -> Answer:
        if self._tenders is not None and tid not in self._tenders:
            return RecordedAnswers(self._recordings).answer(tid)
        tender_id = golden_tender(tid, self._sources)
        self._extract(tid, tender_id)
        label_tender(
            tender_id
        )  # FR-021: from the documents; a fixture has no portal field
        data = recording(tid, tender_id)
        self._recordings.mkdir(parents=True, exist_ok=True)
        path = self._recordings / f"{tid}.json"
        path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", "utf-8")
        return parse_answer(tid, data)

    def _extract(self, tid: str, tender_id: int) -> None:
        for _ in range(self._rounds):
            progress = advance(tender_id, priority=Priority.TRAINING)
            if progress.state == "DONE":
                return
            if progress.state == "FAILED":
                raise AnswerError(f"{tid}: extraction failed; see llm_task.error")
            if not self._run_queue():
                time.sleep(self._pause_s)
        raise AnswerError(f"{tid}: extraction not finished; run it again later")


def recording(tid: str, tender_id: int) -> dict[str, Any]:
    """The saved requirements in the form of a recorded answer (`answers.py`)."""
    rows = Requirement.objects.filter(tender_id=tender_id).select_related(
        "source_document"
    )
    return {
        "tid": tid,
        "method_code": Tender.objects.get(pk=tender_id).method_code,
        "is_software": None,  # FR-017
        "requirements": [_item(row) for row in rows.order_by("id")],
    }


def _item(row: Requirement) -> dict[str, Any]:
    document = row.source_document
    sheet = None
    if document is not None and document.title.endswith(".xlsx.txt"):
        sheet = (
            DocChunk.objects.filter(document=document, page_from=row.source_page)
            .values_list("section", flat=True)
            .first()
        )
    return {
        "stage": row.stage,
        "code": row.code or "",
        "requirement_type": row.requirement_type,
        "text": row.text,
        "normalised": row.normalised or {},
        "lot_no": row.lot_no,
        "source_document": document.title if document else None,
        "source_page": None if sheet else row.source_page,
        "source_sheet": sheet,
        "source_snippet": row.source_snippet,
        "confidence": float(row.confidence) if row.confidence is not None else None,
    }
