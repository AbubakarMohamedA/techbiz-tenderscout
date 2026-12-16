"""A stored pack becomes one labelled `document` row per file, and each file is then processed."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from django.utils import timezone

from tenderscout.db.models import AuditLog, DocChunk, Document
from tenderscout.documents import pack_rows, process
from tenderscout.documents.errors import ArchiveRefused
from tenderscout.documents.pack_rows import store_pack
from tenderscout.documents.process import process_document
from tenderscout.tasks import process as tasks
from tests.db.factories import make_document, make_tender
from tests.documents import egp
from tests.documents.store import MemoryStore

pytestmark = [pytest.mark.fr("FR-071"), pytest.mark.django_db]


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> MemoryStore:
    fake = MemoryStore()
    for module in (process, pack_rows):
        monkeypatch.setattr(module, "object_store_from_settings", lambda: fake)
    return fake


def _stored_zip(store: MemoryStore, data: bytes, tender: Any, **values: Any) -> Any:
    sha = hashlib.sha256(data).hexdigest()
    store.files[sha] = data
    defaults: dict[str, Any] = {
        "portal": "EGP",
        "storage_key": sha,
        "sha256": sha,
        "downloaded_at": datetime(2026, 12, 31, 22, tzinfo=UTC),  # 2027 in Nairobi
    }
    return make_document(tender, **(defaults | values))


@pytest.fixture
def pack(store: MemoryStore, tmp_path: Path) -> Any:
    data = egp.make_pack(tmp_path).read_bytes()
    return _stored_zip(store, data, make_tender(), portal_doc_id="40001")


def _rows(pack: Any) -> dict[str, Any]:
    rows = Document.objects.filter(tender=pack.tender).exclude(pk=pack.pk)
    return {row.pack_path or "": row for row in rows}


def test_every_file_gets_a_row_with_its_labels(pack: Any, store: MemoryStore) -> None:
    ids = store_pack(pack.pk)
    rows = _rows(pack)
    assert len(rows) == 9  # ten files, two of them the same bytes
    assert ids == sorted(row.pk for row in rows.values())
    form = rows[egp.FORMS + "40001_FORM FIN – 1....xlsx"]
    assert (form.origin, form.doc_type, form.form_id, form.form_title, form.title) == (
        "EGP_GENERATED",
        "OTHER",
        "FIN_SITUATION",
        "FORM FIN – 1 FINANCIAL SITUATION",
        "FORM FIN – 1 FINANCIAL SITUATION",
    )
    tor = rows[egp.TOR + "TOR for the recor....pdf"]
    assert (tor.portal, tor.portal_doc_id, tor.template_id) == ("EGP", None, None)
    assert (tor.origin, tor.doc_type, tor.mime_type) == ("PE", "TOR", "application/pdf")
    assert tor.title == "TOR for the recor..."
    data = store.files[tor.storage_key]
    assert tor.storage_key == f"docs/egp/2027/{pack.tender_id}/{tor.sha256}.pdf"
    assert hashlib.sha256(data).hexdigest() == tor.sha256


def test_a_path_with_a_tab_is_kept_and_the_title_is_clean(pack: Any) -> None:
    store_pack(pack.pk)
    row = _rows(pack)[egp.FORMS + "40001_8 \tFORM CCC-....xlsx"]
    assert row.title == "8 FORM CCC-1 SUMMARY SHEET- CURRENT CONTRACT COMMITMENTS"


def test_the_family_is_kept_on_the_tender(pack: Any) -> None:
    store_pack(pack.pk)
    pack.tender.refresh_from_db()
    assert pack.tender.doc_family == "PPRA_IS"


def test_an_unknown_family_does_not_remove_the_known_one(
    store: MemoryStore, tmp_path: Path
) -> None:
    tender = make_tender(doc_family="PPRA_RFQ")
    data = egp.write_zip(tmp_path / "b.zip", {"notice.docx": b"x"}).read_bytes()
    store_pack(_stored_zip(store, data, tender).pk)
    tender.refresh_from_db()
    assert tender.doc_family == "PPRA_RFQ"


def test_the_audit_row_says_what_was_in_the_pack(pack: Any) -> None:
    store_pack(pack.pk)
    row = AuditLog.objects.get(action="EXTRACTION")
    assert row.entity_id == str(pack.pk)
    assert row.details == {
        "tender_id": pack.tender_id,
        "outcome": "PACK_READ",
        "files": 10,
        "documents": 9,
        "doc_family": "PPRA_IS",
        "scoring": "scoring workbook",
        "known_templates": 0,
        "forms_without_title": 0,
    }


def test_no_scoring_workbook_is_recorded_not_raised(
    store: MemoryStore, tmp_path: Path
) -> None:
    data = egp.make_pack(tmp_path, scored=False).read_bytes()
    store_pack(_stored_zip(store, data, make_tender()).pk)
    details = AuditLog.objects.get(action="EXTRACTION").details
    assert details is not None
    assert details["outcome"] == "PACK_READ"
    assert details["scoring"] == "no scoring workbook"


def test_reading_a_pack_again_changes_nothing(pack: Any) -> None:
    assert store_pack(pack.pk) == store_pack(pack.pk)
    assert Document.objects.filter(tender=pack.tender).count() == 10


def test_a_file_the_portal_also_lists_keeps_its_own_title(
    pack: Any, store: MemoryStore, tmp_path: Path
) -> None:
    notice = egp.pack_files(tmp_path)[egp.BY_PPRA + "Annex 1.docx"]
    listed = make_document(
        pack.tender,
        portal="EGP",
        portal_doc_id="77",
        title="Addendum 1",
        doc_type="ADDENDUM",
        sha256=hashlib.sha256(notice).hexdigest(),
    )
    assert listed.pk in store_pack(pack.pk)
    listed.refresh_from_db()
    assert (listed.title, listed.doc_type) == ("Addendum 1", "ADDENDUM")
    assert listed.storage_key == "docs/x.pdf"
    assert listed.origin == "PPRA_TEMPLATE"
    assert listed.pack_path == egp.BY_PPRA + "Annex 1.docx"


def test_a_refused_pack_is_audited_and_leaves_no_rows(
    store: MemoryStore, tmp_path: Path
) -> None:
    data = egp.write_zip(tmp_path / "b.zip", {"../x.pdf": b"x"}).read_bytes()
    pack = _stored_zip(store, data, make_tender())
    with pytest.raises(ArchiveRefused):
        store_pack(pack.pk)
    assert Document.objects.count() == 1
    details = AuditLog.objects.get(action="EXTRACTION").details
    assert details is not None
    assert details["outcome"] == "ArchiveRefused"


def test_filled_in_answers_do_not_reach_the_chunks(pack: Any) -> None:
    store_pack(pack.pk)
    form = _rows(pack)[egp.FORMS + "40001_FORM CON-1 T....xlsx"]
    process_document(form.pk)
    [chunk] = DocChunk.objects.filter(document=form)
    lines = chunk.text.split("\n")
    assert "CONTRACT NON-PERFORMANCE OCCURRED" in lines
    assert "KIND OF COMPANY" in lines
    assert "PRIME CONTRACTOR" not in chunk.text
    assert "20232025" not in chunk.text
    assert chunk.section == "Form"  # the sheet, for the citation


def test_a_workbook_of_the_entity_keeps_every_cell(
    store: MemoryStore, tmp_path: Path
) -> None:
    path = egp.TOR + "compliance.xlsx"
    data = egp.write_zip(tmp_path / "b.zip", {path: egp.questionnaire()}).read_bytes()
    [row_id] = store_pack(_stored_zip(store, data, make_tender()).pk)
    process_document(row_id)
    assert "OCCURRED | 20232025 | YES" in DocChunk.objects.get().text


def test_a_pack_without_a_download_time_is_filed_under_this_year(
    store: MemoryStore, tmp_path: Path
) -> None:
    data = egp.write_zip(tmp_path / "b.zip", {"notice.pdf": b"x"}).read_bytes()
    pack = _stored_zip(store, data, make_tender(), downloaded_at=None)
    [row_id] = store_pack(pack.pk)
    year = timezone.localtime().year
    key = Document.objects.get(pk=row_id).storage_key
    assert key.startswith(f"docs/egp/{year}/{pack.tender_id}/")


def test_a_pack_without_a_tender_is_a_mistake_of_the_caller(store: MemoryStore) -> None:
    pack = _stored_zip(store, b"zip", None)
    with pytest.raises(ValueError, match="no tender"):
        store_pack(pack.pk)


def test_the_task_unpacks_a_zip_and_sends_each_file_on(
    pack: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent: list[int] = []
    monkeypatch.setattr(tasks.document, "delay", sent.append)
    tasks.document.run(pack.pk)
    assert sent == sorted(row.pk for row in _rows(pack).values())
    outcomes = [r.details["outcome"] for r in AuditLog.objects.all() if r.details]
    assert outcomes == ["PACK_READ"]  # being a ZIP is no failure


def test_the_task_survives_a_refused_pack(store: MemoryStore, tmp_path: Path) -> None:
    data = egp.write_zip(tmp_path / "b.zip", {"../x.pdf": b"x"}).read_bytes()
    tasks.document.run(_stored_zip(store, data, make_tender()).pk)
    assert Document.objects.count() == 1


def test_a_zip_inside_a_pack_is_not_opened(
    store: MemoryStore, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    inner = egp.make_pack(tmp_path).read_bytes()
    data = egp.write_zip(
        tmp_path / "b.zip", {egp.BY_PE + "more.zip": inner}
    ).read_bytes()
    [row_id] = store_pack(_stored_zip(store, data, make_tender()).pk)
    monkeypatch.setattr(tasks.document, "delay", lambda _id: pytest.fail("unpacked"))
    tasks.document.run(row_id)
    assert Document.objects.count() == 2
    details = AuditLog.objects.latest("id").details
    assert details is not None
    assert details["outcome"] == "ArchiveRefused"
