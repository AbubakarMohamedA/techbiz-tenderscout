"""Every stored file is scanned before it is opened (§16). Without a scanner the servers refuse to
go on; a developer's machine warns."""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

import pytest

from tenderscout.db.models import AuditLog, DocChunk, Notification
from tenderscout.documents import scan
from tenderscout.documents.errors import DocumentError, InfectedFile
from tenderscout.documents.process import process_document
from tenderscout.documents.scan import ScannerMissing, check_for_viruses
from tenderscout.parser import client
from tenderscout.tasks.process import document as document_task
from tests.db.factories import make_document, make_tender
from tests.documents.pdfs import mixed_pdf
from tests.documents.store import MemoryStore
from tests.security.clamd import VIRUS, FakeClamd

pytestmark = pytest.mark.fr("FR-048")
Safety = Callable[..., None]


def test_a_clean_file_is_sent_whole(
    clamd: FakeClamd, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(scan, "BLOCK", 7)
    check_for_viruses(b"a clean file of several blocks")
    assert clamd.scanned == [b"a clean file of several blocks"]


def test_an_infected_file_is_refused_with_the_name_of_the_virus(
    clamd: FakeClamd,
) -> None:
    with pytest.raises(InfectedFile, match=r"the virus scanner found Test\.Virus"):
        check_for_viruses(b"x" + VIRUS)


def test_a_file_the_scanner_cannot_scan_is_refused(clamd: FakeClamd) -> None:
    clamd.reply = b"INSTREAM size limit exceeded. ERROR\0"
    with pytest.raises(DocumentError, match="could not scan"):
        check_for_viruses(b"large")
    # It reached one of its limits: no virus, but not known to be clean.
    clamd.reply = b"stream: Heuristics.Limits.Exceeded.MaxScanSize FOUND\0"
    with pytest.raises(DocumentError, match="could not scan") as refused:
        check_for_viruses(b"large")
    assert not isinstance(refused.value, InfectedFile)


@pytest.mark.parametrize("address", ["", "127.0.0.1:9", "/nowhere/clamd.sock"])
@pytest.mark.parametrize("app_env", ["staging", "production"])
def test_without_a_scanner_the_servers_fail_closed(
    safety: Safety, address: str, app_env: str
) -> None:
    safety(app_env, clamd_address=address)
    with pytest.raises(ScannerMissing, match="scanner missing"):
        check_for_viruses(b"anything")


def test_an_answer_that_breaks_off_is_no_clean_file(
    safety: Safety, clamd: FakeClamd
) -> None:
    safety("production", clamd_address=clamd.address)
    clamd.reply = b"stream: O"
    with pytest.raises(ScannerMissing):
        check_for_viruses(b"anything")


def test_without_a_scanner_development_warns_and_goes_on(
    safety: Safety, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    safety("dev", clamd_address="")
    monkeypatch.setattr(logging.getLogger("tenderscout"), "propagate", True)
    with caplog.at_level(logging.WARNING, logger="tenderscout"):
        check_for_viruses(b"anything")
    assert "scan.skipped" in [record.getMessage() for record in caplog.records]


@pytest.mark.django_db
def test_an_infected_document_is_never_opened(
    store: MemoryStore, clamd: FakeClamd, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(client, "_ask", lambda *_a, **_k: pytest.fail("opened"))
    row = make_document(make_tender())
    store.files[row.storage_key] = b"%PDF-1.7 " + VIRUS
    with pytest.raises(InfectedFile):
        process_document(row.pk)
    audit = AuditLog.objects.get(entity="document", action="EXTRACTION")
    assert audit.details["outcome"] == "InfectedFile"
    assert not DocChunk.objects.exists()
    document_task(row.pk)  # the task reports it and does not fail


@pytest.mark.django_db
def test_documents_wait_and_people_are_told_when_the_scanner_is_missing(
    store: MemoryStore, safety: Safety, tmp_path: Path
) -> None:
    safety("production", clamd_address="")
    row = make_document(make_tender())
    store.files[row.storage_key] = mixed_pdf(tmp_path / "x.pdf").read_bytes()
    for _ in range(2):
        with pytest.raises(ScannerMissing):
            document_task(row.pk)
    told = Notification.objects.filter(template="documents_waiting")
    assert told.count() == 2  # the owner and the System Admin, once a day
    assert "scanner missing" in told[0].payload["text"]
    assert not DocChunk.objects.exists()
