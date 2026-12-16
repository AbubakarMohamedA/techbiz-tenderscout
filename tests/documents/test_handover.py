"""Every stored document goes to the processor exactly once."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from celery import current_app
from kombu.exceptions import OperationalError
from redis import Redis

from common.storage import sha256_hex
from tenderscout.db.models import AuditLog, Document
from tenderscout.documents import pack_rows, process
from tenderscout.documents.handover import send_documents
from tenderscout.tasks.process import document as document_task
from tests.db.factories import SHA_B, make_document, make_tender
from tests.documents.egp import write_zip
from tests.documents.queued import sent_documents
from tests.documents.store import MemoryStore
from tests.scheduling.conftest import redis_client

__all__ = ["redis_client"]
pytestmark = [pytest.mark.fr("FR-017"), pytest.mark.django_db]


def test_a_new_document_is_sent_once(redis_client: Redis) -> None:
    tender, other = make_tender(), make_tender()
    first, elsewhere = make_document(tender), make_document(other)

    assert send_documents(tender.pk) == 1
    assert send_documents(tender.pk) == 0
    second = make_document(tender, sha256=SHA_B)
    assert send_documents(tender.pk) == 1
    assert sent_documents(redis_client) == [first.pk, second.pk]
    assert send_documents() == 1  # whatever an earlier run left
    assert sent_documents(redis_client)[-1] == elsewhere.pk
    rows = AuditLog.objects.filter(entity="document", details__outcome="SENT")
    assert rows.count() == 3


def test_what_was_processed_or_came_out_of_a_pack_is_not_sent(
    redis_client: Redis,
) -> None:
    tender = make_tender()
    make_document(tender, mime_type="application/pdf")
    make_document(tender, sha256=SHA_B, pack_path="forms/a.xlsx")  # FR-071 sends it
    assert send_documents() == 0


def test_without_the_job_queue_nothing_is_marked_and_it_is_sent_later(
    redis_client: Redis, monkeypatch: pytest.MonkeyPatch
) -> None:
    document = make_document(make_tender())

    def broken(*_args: Any, **_options: Any) -> None:
        raise OperationalError("no broker")

    with monkeypatch.context() as patch:
        patch.setattr(current_app, "send_task", broken)
        assert send_documents() == 0
    assert not AuditLog.objects.exists()
    assert send_documents() == 1
    assert sent_documents(redis_client) == [document.pk]


def test_a_file_that_the_portal_also_lists_is_not_sent_again_by_its_pack(
    redis_client: Redis, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    store = MemoryStore()
    for module in (process, pack_rows):
        monkeypatch.setattr(module, "object_store_from_settings", lambda: store)
    notice = b"%PDF-1.7 the notice"
    files = {"notice.pdf": notice, "b.pdf": b"%PDF-1.7 b"}
    store.files["pack"] = write_zip(tmp_path / "p.zip", files).read_bytes()
    tender = make_tender()
    sha = sha256_hex(notice)
    listed = make_document(tender, portal="EGP", portal_doc_id="1", sha256=sha)
    pack = make_document(tender, portal="EGP", sha256=SHA_B, storage_key="pack")
    send_documents()

    document_task.apply(args=(pack.pk,), throw=True)

    inside = Document.objects.get(tender=tender, pack_path="b.pdf")
    assert sent_documents(redis_client) == [listed.pk, pack.pk, inside.pk]
    assert send_documents() == 0
