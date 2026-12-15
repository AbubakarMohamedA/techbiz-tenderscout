"""A stored document becomes `doc_chunk` rows with sections, pages and embeddings (§6.3)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from django.conf import settings

from common.storage import ObjectNotFoundError
from tenderscout.db.models import AuditLog, DocChunk
from tenderscout.documents import process
from tenderscout.documents.errors import UnsupportedDocument
from tenderscout.documents.process import process_document
from tenderscout.embeddings import model, search_chunks
from tenderscout.tasks.process import document as document_task
from tests.db.factories import make_document, make_tender
from tests.documents.pdfs import mixed_pdf

pytestmark = [pytest.mark.fr("FR-019"), pytest.mark.django_db]

FIXTURES = Path(__file__).parents[1] / "fixtures/documents"


class FakeStore:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    def get(self, key: str) -> bytes:
        if key not in self.files:
            raise ObjectNotFoundError(key)
        return self.files[key]


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> FakeStore:
    fake = FakeStore()
    monkeypatch.setattr(process, "object_store_from_settings", lambda: fake)
    return fake


@pytest.fixture
def doc(store: FakeStore) -> Any:
    store.files["docs/x.pdf"] = (FIXTURES / "invitation.doc").read_bytes()
    return make_document(make_tender())


def test_a_document_is_stored_as_chunks_with_section_pages_and_embedding(
    doc: Any,
) -> None:
    assert process_document(doc.pk) == 2
    rows = list(DocChunk.objects.filter(document=doc).order_by("id"))
    assert [(r.section, r.page_from, r.page_to) for r in rows] == [
        ("Invitation to Tender", 1, 1),
        ("Evaluation and Qualification Criteria", 2, 2),
    ]
    assert all(r.embedding is not None for r in rows)
    doc.refresh_from_db()
    assert (doc.pages, doc.ocr_used) == (2, False)
    assert doc.mime_type == "application/msword"
    hit = search_chunks("valid tax compliance certificate", limit=1)[0]
    assert hit.chunk.page_from == 2


def test_ocr_used_is_recorded_on_the_document(
    doc: Any, store: FakeStore, tmp_path: Path
) -> None:
    store.files["docs/x.pdf"] = mixed_pdf(tmp_path / "scan.pdf").read_bytes()
    process_document(doc.pk)
    doc.refresh_from_db()
    assert doc.ocr_used is True
    assert doc.pages == 2


def test_processing_again_replaces_the_chunks(doc: Any) -> None:
    process_document(doc.pk)
    process_document(doc.pk)
    assert DocChunk.objects.filter(document=doc).count() == 2


def test_an_audit_row_is_written_without_document_text(doc: Any) -> None:
    process_document(doc.pk)
    row = AuditLog.objects.get(action="EXTRACTION")
    assert (row.entity, row.entity_id) == ("document", str(doc.pk))
    assert row.details == {
        "tender_id": doc.tender_id,
        "outcome": "READ",
        "type": "DOC",
        "pages": 2,
        "ocr_pages": 0,
        "chunks": 2,
    }


def test_a_file_that_cannot_be_read_is_audited_and_keeps_the_old_chunks(
    doc: Any, store: FakeStore
) -> None:
    process_document(doc.pk)
    store.files["docs/x.pdf"] = b"MZ an executable"
    with pytest.raises(UnsupportedDocument):
        process_document(doc.pk)
    assert DocChunk.objects.filter(document=doc).count() == 2
    details = AuditLog.objects.filter(action="EXTRACTION").latest("id").details
    assert details is not None
    assert details["outcome"] == "UnsupportedDocument"


def test_the_task_goes_to_the_process_queue_and_survives_a_bad_file(
    doc: Any, store: FakeStore
) -> None:
    assert settings.CELERY_TASK_ROUTES["process.document"] == {"queue": "process"}
    document_task.apply(args=(doc.pk,), throw=True)
    assert DocChunk.objects.filter(document=doc).count() == 2
    store.files["docs/x.pdf"] = b"MZ"
    document_task.apply(args=(doc.pk,), throw=True)  # audited, not retried
    store.files.clear()
    with pytest.raises(ObjectNotFoundError):  # storage trouble is not the file's fault
        document_task.apply(args=(doc.pk,), throw=True)


def test_chunks_are_kept_when_the_embedding_model_is_missing(
    doc: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    def missing() -> Any:
        raise model.EmbeddingError("not on this machine")

    monkeypatch.setattr(model, "make_embedder", missing)
    with pytest.raises(model.EmbeddingError):
        process_document(doc.pk)
    assert DocChunk.objects.filter(document=doc, embedding=None).count() == 2
