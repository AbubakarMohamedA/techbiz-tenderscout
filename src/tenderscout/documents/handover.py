"""Stored documents go to the processor (`process.document`) exactly once (ADR 0037).

A document that was sent has an audit row with outcome SENT. The row and the job are made
together: without the job queue nothing is marked, and the next call sends the document. Files out
of a ZIP are not looked at here: the processor sends those itself (`pack_rows`).
"""

from __future__ import annotations

import logging

from celery import current_app
from django.db import connection, transaction
from django.db.models import CharField, Exists, OuterRef, QuerySet
from django.db.models.functions import Cast
from kombu.exceptions import OperationalError

from common.logging import log_event
from tenderscout import audit
from tenderscout.db.models import AuditLog, Document

TASK = "process.document"
SENT = "SENT"
_LOCK_SPACE = 17017  # pg_advisory_xact_lock(space, document id): this module's locks

logger = logging.getLogger("tenderscout.documents")


def send_documents(tender_id: int | None = None) -> int:
    """Send the tender's new documents, or everyone's; returns how many. Call it after the
    documents are committed: a worker may start at once."""
    documents = _unsent()
    if tender_id is not None:
        documents = documents.filter(tender_id=tender_id)
    sent = 0
    for document in documents.order_by("id"):
        try:
            sent += _send(document)
        except OperationalError as exc:
            log_event(logger, "document.not_sent", level=logging.WARNING, exc=exc)
            break  # the others would fail too
    return sent


def was_sent(document_id: int) -> bool:
    return _marks().filter(entity_id=str(document_id)).exists()


def _marks() -> QuerySet[AuditLog]:
    return AuditLog.objects.filter(
        action=audit.Action.EXTRACTION, entity="document", details__outcome=SENT
    )


def _unsent() -> QuerySet[Document]:
    """Not read yet, not out of a ZIP, and not sent."""
    marks = _marks().filter(entity_id=Cast(OuterRef("pk"), CharField()))
    return Document.objects.filter(~Exists(marks), mime_type=None, pack_path=None)


def _send(document: Document) -> bool:
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_advisory_xact_lock(%s, %s)",
                [_LOCK_SPACE, document.pk % 2**31],
            )
        if was_sent(document.pk):  # by another process, a moment ago
            return False
        audit.record(
            audit.Action.EXTRACTION,
            actor=audit.SYSTEM,
            entity="document",
            entity_id=document.pk,
            tender_id=document.tender_id,
            details={"outcome": SENT},
        )
        current_app.send_task(TASK, args=[document.pk])
    return True
