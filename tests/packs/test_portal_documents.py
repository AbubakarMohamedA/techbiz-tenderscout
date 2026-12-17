"""The ZIP of the portal's documents, exactly as downloaded (§13.6)."""

from __future__ import annotations

import pytest

from common.storage import ObjectStore, StorageError, StorageIntegrityError
from tenderscout.db.models import Document, TenderBundle
from tenderscout.packs import build_bundle
from tenderscout.portals.egp.manual import Intake, IntakeFile, take_in
from tests.packs.tenders import (
    ADDENDUM,
    NOTICE_NAME,
    REF,
    RFP_NAME,
    egp_file,
    egp_notice,
    egp_tender,
    full_zip,
    ippms,
    portal_zip,
    ppip_file,
    ppip_tender,
    zipped,
)

pytestmark = [
    pytest.mark.fr("FR-031"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("notice_html"),
]


def test_the_zip_has_every_portal_document_with_its_name_and_order(
    store: ObjectStore,
) -> None:
    tender = ippms(store)
    bundle = build_bundle(tender.pk, store)

    files = portal_zip(store, bundle)
    assert list(files.items()) == [  # the portal's order, not that of the downloads
        (f"01_{NOTICE_NAME}", b"%PDF the notice"),
        (f"02_{RFP_NAME}", b"%PDF the RFP"),
    ]
    key = f"bundles/{tender.pk}/v1/{REF}_Portal_Documents.zip"
    assert bundle.row.portal_docs_zip_key == key
    inside = full_zip(store, bundle)
    for name, data in files.items():
        assert inside[f"01_Portal_Documents/{name}"] == data


def test_original_zips_are_kept_untouched(store: ObjectStore) -> None:
    pack = zipped({"Forms/a.txt": b"a" * 500, "Notice.pdf": b"%PDF n"})
    tender = egp_tender()
    egp_file(store, tender, "document:v1", pack, "40448_Tender Document.zip")
    bundle = build_bundle(tender.pk, store)

    name = "01_40448_Tender Document.zip"
    assert portal_zip(store, bundle) == {name: pack}
    assert full_zip(store, bundle)[f"01_Portal_Documents/{name}"] == pack


def test_files_out_of_a_zip_are_not_portal_documents(store: ObjectStore) -> None:
    pack = zipped({"Notice.pdf": b"%PDF n"})
    tender = egp_tender()
    egp_file(store, tender, "document:v1", pack, "pack.zip")
    stored = store.put_document("EGP", 2026, tender.pk, b"%PDF n", "pdf")
    Document.objects.create(
        tender=tender,
        portal="EGP",
        title="Notice.pdf",
        pack_path="Notice.pdf",
        sha256=stored.sha256,
        storage_key=stored.key,
    )
    assert list(portal_zip(store, build_bundle(tender.pk, store))) == ["01_pack.zip"]


def test_the_same_bytes_listed_twice_are_there_twice(store: ObjectStore) -> None:
    tender = ppip_tender()
    ppip_file(store, tender, "1631168", b"%PDF same", "a.pdf")
    ppip_file(store, tender, "1631198", b"%PDF same", "b.pdf")
    assert Document.objects.count() == 1
    files = portal_zip(store, build_bundle(tender.pk, store))
    assert files == {"01_a.pdf": b"%PDF same", "02_b.pdf": b"%PDF same"}


def test_addenda_come_after_the_documents_and_in_their_own_folder(
    store: ObjectStore,
) -> None:
    tender = ippms(store, addenda=[ADDENDUM])
    name = "9-clarifications.pdf"
    ppip_file(store, tender, "77", b"%PDF addendum", name, "ADDENDUM")
    bundle = build_bundle(tender.pk, store)
    assert list(portal_zip(store, bundle))[2] == f"03_{name}"
    inside = full_zip(store, bundle)
    addenda = [n for n in inside if n.startswith("05_Addenda/")]
    assert addenda == [f"05_Addenda/01_{name}"]
    assert inside[addenda[0]] == b"%PDF addendum"


def test_an_addendum_inside_an_egp_pack_is_in_the_addenda_folder(
    store: ObjectStore,
) -> None:
    tender = egp_tender()
    path = "ADDENDUM/Addendum 1.pdf"
    egp_file(store, tender, "document:v1", zipped({path: b"%PDF add"}), "pack.zip")
    stored = store.put_document("EGP", 2026, tender.pk, b"%PDF add", "pdf")
    Document.objects.create(
        tender=tender,
        portal="EGP",
        title="Addendum 1.pdf",
        doc_type="ADDENDUM",
        pack_path=path,
        sha256=stored.sha256,
        storage_key=stored.key,
    )
    inside = full_zip(store, build_bundle(tender.pk, store))
    assert inside["05_Addenda/01_Addendum 1.pdf"] == b"%PDF add"


def test_a_file_the_portal_no_longer_shows_is_not_in_the_zip(
    store: ObjectStore,
) -> None:
    tender = ippms(store)
    ppip_file(store, tender, "5", b"%PDF withdrawn", "old.pdf")
    bundle = build_bundle(tender.pk, store)
    assert list(portal_zip(store, bundle)) == [f"01_{NOTICE_NAME}", f"02_{RFP_NAME}"]
    assert [entry.name for entry in bundle.register.replaced] == ["old.pdf"]


def test_egp_gives_the_newest_version_of_each_file(store: ObjectStore) -> None:
    tender = egp_tender()
    egp_notice(store, tender, b"%PDF notice page")
    egp_file(store, tender, "attachment-1:v1", b"%PDF tor", "ToR.pdf")
    egp_file(store, tender, "document:v1", b"%PDF old", "Tender.pdf")
    egp_file(store, tender, "attachment-1:v2", b"%PDF tor", "ToR.pdf")  # same bytes
    egp_file(store, tender, "document:v2", b"%PDF new", "Tender.pdf")
    bundle = build_bundle(tender.pk, store)
    files = portal_zip(store, bundle)
    assert files == {"01_ToR.pdf": b"%PDF tor", "02_Tender.pdf": b"%PDF new"}
    assert [entry.name for entry in bundle.register.replaced] == ["Tender.pdf"]


def test_files_given_by_hand_are_portal_documents(store: ObjectStore) -> None:
    files = [
        IntakeFile("Tender Notice.pdf", b"%PDF a"),
        IntakeFile("ToR.pdf", b"%PDF b"),
    ]
    result = take_in(Intake("KEN/9", "bid-manager", files), store)
    # The pack reader renames a file that it finds again inside a ZIP: the first name counts.
    Document.objects.filter(title="ToR.pdf").update(
        title="other.pdf", pack_path="x/other.pdf"
    )
    bundle = build_bundle(result.tender_id, store)
    assert list(portal_zip(store, bundle)) == ["01_Tender Notice.pdf", "02_ToR.pdf"]


def test_a_file_given_by_hand_and_then_downloaded_is_there_once(
    store: ObjectStore,
) -> None:
    files = [IntakeFile("my copy.pdf", b"%PDF a")]
    intake = Intake("KEN/1", "bid-manager", files, egp_tender_id="40448")
    tender = egp_tender()
    take_in(intake, store)
    egp_file(store, tender, "document:v1", b"%PDF a", "Tender.pdf")
    assert list(portal_zip(store, build_bundle(tender.pk, store))) == ["01_Tender.pdf"]


def test_a_tender_without_files_has_no_documents_zip(store: ObjectStore) -> None:
    bundle = build_bundle(egp_tender().pk, store)
    assert bundle.row.portal_docs_zip_key is None
    assert bundle.row.bundle_zip_key is not None


def test_a_damaged_or_lost_file_makes_no_bundle(store: ObjectStore) -> None:
    tender = ippms(store)
    document = Document.objects.filter(doc_type="NOTICE")
    document.update(sha256="b" * 64)
    with pytest.raises(StorageIntegrityError, match="1796283208087"):
        build_bundle(tender.pk, store)
    document.update(storage_key="docs/gone.pdf")
    with pytest.raises(StorageError, match="not found"):
        build_bundle(tender.pk, store)
    assert not TenderBundle.objects.exists()
