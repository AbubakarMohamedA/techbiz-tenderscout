"""Processing jobs: one document (§6.3), and the 23:30 job of §8.1: the Compliance Register check and
the portfolio re-index, which is a placeholder: the FR named in its log line builds it."""

from __future__ import annotations

import logging

from celery import shared_task

from common.logging import log_event
from tenderscout.compliance import check_register
from tenderscout.documents.errors import ArchiveFound, DocumentError
from tenderscout.documents.handover import was_sent
from tenderscout.documents.pack_rows import store_pack
from tenderscout.documents.process import process_document
from tenderscout.documents.scan import ScannerMissing
from tenderscout.monitoring.alerts import documents_wait
from tenderscout.parser.client import ParserMissing
from tenderscout.scoring import save_workbook

logger = logging.getLogger("tenderscout.tasks")


# The scanner or the parser is down: nothing is read without them. The document is tried again
# after 1, 2, 4 ... minutes, then every hour for a day.
_DOWN = (ScannerMissing, ParserMissing)


@shared_task(
    name="process.document",
    autoretry_for=_DOWN,
    retry_backoff=60,
    retry_backoff_max=3600,
    max_retries=30,
)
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
                if not was_sent(file_id):  # the portal listed the same file itself
                    document.delay(file_id)
    except _DOWN as error:
        documents_wait(str(error))
        raise
    except DocumentError as error:
        # The file's own fault, already in the audit log: trying again would not help.
        code = type(error).__name__
        log_event(logger, "document.unreadable", level=logging.WARNING, code=code)


@shared_task(name="process.portfolio_reindex")
def portfolio_reindex() -> None:
    """Compliance Register expiry check (§12.3), and the portfolio re-index, which is not built."""
    check_register()
    log_event(logger, "task.not_built", code="FR-050")
