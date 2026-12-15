"""From a stored `document` row to its `doc_chunk` rows (§6.3 step 5)."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from django.db import transaction

from common.storage import object_store_from_settings
from tenderscout.audit import SYSTEM, Action, record
from tenderscout.db.models import DocChunk, Document
from tenderscout.documents.chunks import ChunkText, make_chunks
from tenderscout.documents.errors import DocumentError
from tenderscout.documents.sections import find_sections
from tenderscout.documents.text import Content, read_document
from tenderscout.embeddings import embed_pending_chunks


def process_document(document_id: int) -> int:
    """Read the document, replace its chunks, embed them; return how many there are.

    A file that cannot be read raises a DocumentError: that is audited, and the chunks of an
    earlier reading stay."""
    document = Document.objects.get(pk=document_id)
    data = object_store_from_settings().get(document.storage_key)
    with TemporaryDirectory(prefix="tenderscout-doc-") as folder:
        path = Path(folder) / "document"
        path.write_bytes(data)
        try:
            content = read_document(path, Path(folder))
        except DocumentError as error:
            _audit(document, outcome=type(error).__name__, reason=str(error))
            raise
    chunks = make_chunks(find_sections(content.pages))
    _store(document, content, chunks)
    # After the commit: without the model the text is kept, and embedded on the next call.
    embed_pending_chunks(document_ids=[document.pk])
    return len(chunks)


def _store(document: Document, content: Content, chunks: list[ChunkText]) -> None:
    with transaction.atomic():
        # One writer at a time, so two workers never leave two sets of chunks.
        Document.objects.select_for_update().get(pk=document.pk)
        DocChunk.objects.filter(document=document).delete()
        DocChunk.objects.bulk_create(
            DocChunk(
                document=document,
                section=chunk.section,
                page_from=chunk.page_from,
                page_to=chunk.page_to,
                text=chunk.text,
            )
            for chunk in chunks
        )
        document.mime_type = content.file_type.value
        document.pages = len(content.pages)
        document.ocr_used = content.ocr_used
        document.save(update_fields=["mime_type", "pages", "ocr_used"])
        _audit(
            document,
            outcome="READ",
            type=content.file_type.name,
            pages=len(content.pages),
            ocr_pages=sum(page.ocr for page in content.pages),
            chunks=len(chunks),
        )


def _audit(document: Document, **details: object) -> None:
    record(
        Action.EXTRACTION,
        actor=SYSTEM,
        entity="document",
        entity_id=document.pk,
        tender_id=document.tender_id,
        details=details,
    )
