"""Files given by hand join the normal pipeline (§3.1.1): each goes to the processor exactly once, and
the person's choice of the tender counts as for /promote."""

from __future__ import annotations

from typing import Any

import pytest
from celery import current_app
from kombu.exceptions import OperationalError
from redis import Redis
from types_boto3_s3 import S3Client

from common.storage import ObjectStore
from tenderscout.classify.decisions import Step, ask
from tenderscout.db.models import AuditLog, Document, Tender
from tenderscout.documents.handover import send_documents
from tenderscout.portals.egp.manual import Intake, IntakeFile, take_in
from tests.documents.queued import sent_documents
from tests.scheduling.conftest import redis_client
from tests.storage.conftest import storage_config

__all__ = ["redis_client"]
pytestmark = [pytest.mark.fr("FR-017"), pytest.mark.django_db]

NOTICE = IntakeFile("Tender Notice.pdf", b"%PDF-1.7 notice")
PACK = IntakeFile("document.zip", b"PK stand-in")


@pytest.fixture
def store(s3: S3Client) -> ObjectStore:
    return ObjectStore(storage_config())


def intake(*files: IntakeFile) -> Intake:
    return Intake(tender_ref="A/1/2026", supplied_by="bid-manager", files=files)


def test_each_file_given_by_hand_is_processed_once(
    store: ObjectStore, redis_client: Redis
) -> None:
    result = take_in(intake(NOTICE), store)
    take_in(intake(NOTICE, PACK), store)

    documents = Document.objects.filter(tender_id=result.tender_id).order_by("id")
    assert sent_documents(redis_client) == [d.pk for d in documents]
    assert len(documents) == 2


def test_a_tender_given_by_hand_is_wanted_by_the_persons_choice(
    store: ObjectStore, redis_client: Redis
) -> None:
    tender_id = take_in(intake(NOTICE), store).tender_id
    take_in(intake(PACK), store)

    assert Tender.objects.get(pk=tender_id).is_software is True
    assert ask(tender_id) is Step.WANTED  # the classifier does not overrule a person
    [row] = AuditLog.objects.filter(entity="tender_classification")
    assert (row.actor, row.details["by"]) == ("bid-manager", "PERSON")


def test_without_the_job_queue_the_files_are_kept_and_sent_later(
    store: ObjectStore, redis_client: Redis, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_args: Any, **_options: Any) -> None:
        raise OperationalError("no broker")

    with monkeypatch.context() as patch:
        patch.setattr(current_app, "send_task", broken)
        assert take_in(intake(NOTICE), store).stored == 1
    assert send_documents() == 1  # the end of the next main run
    assert sent_documents(redis_client) == [Document.objects.get().pk]
