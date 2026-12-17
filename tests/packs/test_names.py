"""Original file names, made safe without changing more than needed (§13.6)."""

from __future__ import annotations

import pytest

from common.storage import ObjectStore
from tenderscout.packs import build_bundle
from tenderscout.packs.names import file_name, ref_part
from tests.db.factories import make_document, make_tender
from tests.packs.tenders import egp_file, egp_tender, portal_zip

pytestmark = pytest.mark.fr("FR-031")


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("RFP – Système (Final) v2.pdf", "RFP – Système (Final) v2.pdf"),
        ("../../etc/passwd", "etcpasswd"),
        ('a<b>:"c|?*.pdf', "abc.pdf"),
        ("C:\\temp\\x.pdf", "Ctempx.pdf"),
        ("tab\there\n\x00.pdf", "tabhere.pdf"),
        ("invoice\u202efdp.exe", "invoicefdp.exe"),  # would show as invoiceexe.pdf
        ("name.pdf. ", "name.pdf"),
        ("///", "document"),
    ],
)
def test_only_unsafe_characters_are_removed(name: str, expected: str) -> None:
    assert file_name(name) == expected


def test_a_very_long_name_keeps_its_extension() -> None:
    name = file_name("é" * 400 + ".pdf")
    assert name.endswith("é.pdf")
    assert len(name.encode()) <= 200


@pytest.mark.parametrize(
    ("ref", "expected"),
    [
        ("AFA/732/RFQ/0078/2026-27", "AFA_732_RFQ_0078_2026-27"),
        (None, "Tender-7"),
        ("///", "Tender-7"),
        ("X" * 300, "X" * 80),
    ],
)
def test_the_reference_as_a_file_name_part(ref: str | None, expected: str) -> None:
    assert ref_part(ref, 7) == expected


@pytest.mark.django_db
@pytest.mark.usefixtures("notice_html")
@pytest.mark.parametrize(
    ("columns", "expected"),
    [
        (
            {"source_url": "https://tenders.go.ke/s/1-tender%20notice.pdf"},
            "01_1-tender notice.pdf",
        ),
        (
            {
                "title": "Tender document",
                "source_url": "https://egpkenya.go.ke/#/a.b/1",
            },
            "01_Tender document.zip",
        ),
        ({"title": "ToR.zip"}, "01_ToR.zip"),
        ({}, "01_document.zip"),
    ],
)
def test_a_file_from_before_names_were_kept(
    store: ObjectStore, columns: dict[str, str], expected: str
) -> None:
    tender = make_tender()
    stored = store.put_document("PPIP", 2026, tender.pk, b"data", "zip")
    make_document(
        tender, portal="PPIP", storage_key=stored.key, sha256=stored.sha256, **columns
    )
    assert list(portal_zip(store, build_bundle(tender.pk, store))) == [expected]


@pytest.mark.django_db
@pytest.mark.usefixtures("notice_html")
def test_more_than_99_files_keep_their_order(store: ObjectStore) -> None:
    tender = egp_tender()
    for n in range(1, 101):
        egp_file(store, tender, f"attachment-{n}:v1", f"file {n}".encode(), f"{n}.txt")
    names = list(portal_zip(store, build_bundle(tender.pk, store)))
    assert names == sorted(names)
    assert (names[0], names[-1]) == ("001_1.txt", "100_100.txt")
