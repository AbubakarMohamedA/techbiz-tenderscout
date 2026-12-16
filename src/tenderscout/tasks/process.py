"""Processing jobs: one document (§6.3), and the portfolio re-index of §8.1, which is a placeholder:
the FR named in its log line builds it."""

from __future__ import annotations

import logging

from celery import shared_task

from common.logging import log_event
from tenderscout.documents.errors import ArchiveFound, DocumentError
from tenderscout.documents.pack_rows import store_pack
from tenderscout.documents.process import process_document
from tenderscout.scoring import save_workbook

logger = logging.getLogger("tenderscout.tasks")


@shared_task(name="process.document")
def document(document_id: int) -> None:
    """Text, OCR, sections, chunks and embeddings of one `document` row (FR-019). A ZIP becomes a
    row per file, each with a task of its own (FR-071). The scoring tables of a Mark & Score
    workbook are saved as well (FR-073)."""
    try:
        try:
            process_document(document_id)
            save_workbook(document_id)
        except ArchiveFound:
            for file_id in store_pack(document_id):
                document.delay(file_id)
    except DocumentError as error:
        # The file's own fault, already in the audit log: trying again would not help.
        code = type(error).__name__
        log_event(logger, "document.unreadable", level=logging.WARNING, code=code)


@shared_task(name="process.portfolio_reindex")
def portfolio_reindex() -> None:
    """Portfolio re-index and Compliance Register expiry check."""
    log_event(logger, "task.not_built", code="FR-026, FR-050")
