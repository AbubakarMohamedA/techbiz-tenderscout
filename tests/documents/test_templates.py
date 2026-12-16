"""A template a person has reviewed is recognised by its bytes; in any other file the lines that differ
from it are found."""

from __future__ import annotations

import json
from io import StringIO
from pathlib import Path
from typing import Any

import pytest
from django.core.management import CommandError, call_command

from tenderscout.db.models import AuditLog, Document, KnownTemplate, LlmTask
from tenderscout.documents import pack_rows, process
from tenderscout.documents.pack_rows import store_pack
from tenderscout.documents.process import process_document
from tenderscout.documents.sections import Line
from tenderscout.documents.templates import (
    approve_template,
    changes_from,
    reviewed_result,
)
from tenderscout.documents.text import Page, read_document
from tests.db.factories import make_document, make_tender
from tests.documents import egp
from tests.documents.pdfs import text_pdf
from tests.documents.store import MemoryStore

pytestmark = [pytest.mark.fr("FR-071"), pytest.mark.django_db]

REVIEWED = {"requirements": [{"type": "SELF_DECLARATION_NO_CORRUPTION"}]}
CLAUSES = [
    ["1. The tenderer shall not be debarred.", "2. One tender per firm."],
    ["3. Tenders are valid for 120 days.", "4. Prices are in Kenya shillings."],
]
TEMPLATE = egp.BY_PPRA + "SELF-DECLARATION F....pdf"


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> MemoryStore:
    fake = MemoryStore()
    for module in (process, pack_rows):
        monkeypatch.setattr(module, "object_store_from_settings", lambda: fake)
    return fake


def _pdf(folder: Path, pages: list[list[str]]) -> bytes:
    return text_pdf(folder / "t.pdf", pages).read_bytes()


def _row(store: MemoryStore, folder: Path, data: bytes) -> Any:
    """A new tender whose pack holds one file, `data`: that file's row."""
    archive = egp.write_zip(folder / "pack.zip", {TEMPLATE: data})
    tender = make_tender()
    store.files[f"zip{tender.pk}"] = archive.read_bytes()
    pack = make_document(tender, portal="EGP", storage_key=f"zip{tender.pk}")
    [row_id] = store_pack(pack.pk)
    return Document.objects.get(pk=row_id)


def _approve(row: Any, **values: Any) -> KnownTemplate:
    details = {"name": "SD1 and SD2", "reviewed_by": "Bid Manager", "result": REVIEWED}
    return approve_template(row, **(details | values))


def test_a_known_template_is_recognised_by_hash_and_makes_no_claude_call(
    store: MemoryStore, tmp_path: Path, fake_llm: Any
) -> None:
    data = _pdf(tmp_path, CLAUSES)
    first = _row(store, tmp_path, data)
    assert reviewed_result(first) is None  # nobody has reviewed it yet
    template = _approve(first)
    second = _row(store, tmp_path, data)
    process_document(second.pk)
    assert second.template_id == template.pk
    assert reviewed_result(second) == REVIEWED
    assert fake_llm.calls == []
    assert not LlmTask.objects.exists()


def test_a_template_changed_by_one_clause_is_not_known(
    store: MemoryStore, tmp_path: Path
) -> None:
    _approve(_row(store, tmp_path, _pdf(tmp_path, CLAUSES)))
    changed = [CLAUSES[0], ["3. Tenders are valid for 90 days.", CLAUSES[1][1]]]
    row = _row(store, tmp_path, _pdf(tmp_path, changed))
    assert row.template_id is None
    assert reviewed_result(row) is None


def test_lines_that_differ_come_with_their_pdf_page(
    store: MemoryStore, tmp_path: Path
) -> None:
    template = _approve(_row(store, tmp_path, _pdf(tmp_path, CLAUSES)))
    filled = [
        ["A cover page that the template does not have."],
        CLAUSES[0],
        ["3. Tenders are valid for 90 days.", "4. Prices are in   Kenya shillings."],
    ]
    path = text_pdf(tmp_path / "filled.pdf", filled)
    changes = changes_from(template, read_document(path, tmp_path).pages)
    assert changes.added == [
        Line(1, "A cover page that the template does not have."),
        Line(3, "3. Tenders are valid for 90 days."),
    ]
    assert changes.missing == [Line(2, "3. Tenders are valid for 120 days.")]


def test_a_clause_that_was_taken_out_is_found(
    store: MemoryStore, tmp_path: Path
) -> None:
    template = _approve(_row(store, tmp_path, _pdf(tmp_path, CLAUSES)))
    pages = [
        Page(1, "1. The tenderer shall not be debarred."),
        Page(2, "\n".join(CLAUSES[1])),
    ]
    changes = changes_from(template, pages)
    assert changes.added == []
    assert changes.missing == [Line(1, "2. One tender per firm.")]


def test_egps_page_footer_is_not_a_difference(
    store: MemoryStore, tmp_path: Path
) -> None:
    old = [[*CLAUSES[0], egp.FOOTER.format(1, 322)]]
    template = _approve(_row(store, tmp_path, _pdf(tmp_path, old)))
    pages = [Page(1, "\n".join(["1", *CLAUSES[0], egp.FOOTER.format(1, 310)]))]
    # A number on its own can be a mark or a quantity, so it does count.
    assert changes_from(template, pages).added == [Line(1, "1")]


def test_a_repeated_line_is_reported_where_it_was_added(
    store: MemoryStore, tmp_path: Path
) -> None:
    table = [["Item A", "Yes", "Item B", "Yes"], ["Item C", "Item D", "Yes"]]
    template = _approve(_row(store, tmp_path, _pdf(tmp_path, table)))
    pages = [Page(1, "Item A\nYes\nItem B\nYes"), Page(2, "Item C\nYes\nItem D\nYes")]
    assert changes_from(template, pages).added == [Line(2, "Yes")]


def test_approving_links_the_files_already_stored(
    store: MemoryStore, tmp_path: Path
) -> None:
    data = _pdf(tmp_path, CLAUSES)
    rows = [_row(store, tmp_path, data), _row(store, tmp_path, data)]
    template = _approve(rows[0], doc_family="PPRA_IS")
    for row in rows:
        row.refresh_from_db()
        assert row.template_id == template.pk
    assert (template.sha256, template.doc_family) == (rows[0].sha256, "PPRA_IS")


def test_approving_again_replaces_the_result_and_is_audited(
    store: MemoryStore, tmp_path: Path
) -> None:
    row = _row(store, tmp_path, _pdf(tmp_path, CLAUSES))
    _approve(row)
    _approve(row, name="Better name", result={"requirements": []})
    row.refresh_from_db()
    assert KnownTemplate.objects.get().name == "Better name"
    assert reviewed_result(row) == {"requirements": []}
    audit = AuditLog.objects.filter(action="REGISTER_CHANGE")
    assert audit.count() == 2
    last = audit.latest("id")
    assert (last.actor, last.entity) == ("Bid Manager", "known_template")
    assert last.details == {"name": "Better name", "sha256": row.sha256}


def test_only_a_person_can_approve(store: MemoryStore, tmp_path: Path) -> None:
    row = _row(store, tmp_path, _pdf(tmp_path, CLAUSES))
    for name in ("", "  ", "SYSTEM"):
        with pytest.raises(ValueError, match="person"):
            _approve(row, reviewed_by=name)
    with pytest.raises(ValueError, match="family"):
        _approve(row, doc_family="SOMETHING")
    KnownTemplate.objects.create(sha256=row.sha256, name="not reviewed")
    assert _row(store, tmp_path, _pdf(tmp_path, CLAUSES)).template_id is None


def test_a_person_approves_with_a_command(store: MemoryStore, tmp_path: Path) -> None:
    row = _row(store, tmp_path, _pdf(tmp_path, CLAUSES))
    result = tmp_path / "result.json"
    result.write_text(json.dumps(REVIEWED), encoding="utf-8")
    out = StringIO()
    options = {"name": "SD1 and SD2", "reviewed_by": "Bid Manager", "stdout": out}
    call_command("approve_template", str(row.pk), result=str(result), **options)
    row.refresh_from_db()
    assert reviewed_result(row) == REVIEWED
    assert "SD1 and SD2" in out.getvalue()
    with pytest.raises(CommandError, match="no document"):
        call_command("approve_template", "999999", **options)
    result.write_text("[]", encoding="utf-8")
    with pytest.raises(CommandError, match="JSON object"):
        call_command("approve_template", str(row.pk), result=str(result), **options)
