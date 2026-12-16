"""e-GP manual intake (§3.1.1 fallback): a person's downloaded e-GP files and the tender reference
join the normal pipeline as a tender of portal `egp` and source `manual`, with who supplied them.
The email (FR-032), the Board (FR-044) and the Telegram command (FR-043) call this service."""

from __future__ import annotations

import socket
from dataclasses import replace
from typing import Any

import pytest
from types_boto3_s3 import S3Client

from common.storage import ObjectStore, sha256_hex
from tenderscout.db.models import AuditLog, Document, Tender, TenderSource
from tenderscout.portals.by_hand import manual_mark
from tenderscout.portals.egp import manual
from tenderscout.portals.egp.manual import (
    Intake,
    IntakeFile,
    IntakeRefused,
    take_in,
)
from tenderscout.portals.egp.parse import parse_list
from tenderscout.portals.records import store_tender
from tenderscout.portals.types import TenderStub
from tests.portals.egp_site import WORKS, load
from tests.storage.conftest import BUCKET, storage_config

pytestmark = [pytest.mark.fr("FR-080"), pytest.mark.django_db]

REF = "NIRA/913/0463/2026-27"  # the reference of e-GP tender 41495 (WORKS)
NOTICE = IntakeFile("Tender Notice.pdf", b"%PDF-1.7 notice of the tender")
PACK = IntakeFile("document-41495.zip", b"PK stand-in for the tender pack")


@pytest.fixture
def store(s3: S3Client) -> ObjectStore:
    return ObjectStore(storage_config())


def objects(s3: S3Client) -> list[str]:
    return [o["Key"] for o in s3.list_objects_v2(Bucket=BUCKET).get("Contents", [])]


def intake(*files: IntakeFile, **changes: Any) -> Intake:
    values: dict[str, Any] = {
        "tender_ref": REF,
        "supplied_by": "bid-manager",
        "files": files or (NOTICE, PACK),
    }
    return Intake(**(values | changes))


def listed(**changes: Any) -> TenderStub:
    """Tender 41495 as e-GP's Active list shows it."""
    stub = next(
        s
        for s in parse_list(load("active-page-1.json")).stubs
        if s.portal_key == str(WORKS)
    )
    return replace(stub, **changes)


# --- the listed tests -----------------------------------------------------------------------------
def test_files_with_a_reference_are_stored_once_and_create_the_tender(
    store: ObjectStore, s3: S3Client
) -> None:
    copy = IntakeFile("same bytes, other name.pdf", NOTICE.data)
    result = take_in(intake(NOTICE, PACK, copy), store)

    assert result.created
    tender = Tender.objects.get()
    assert (tender.pk, tender.tender_ref) == (result.tender_id, REF)
    assert tender.tender_ref_normalised == "NIRA9130463202627"
    source = TenderSource.objects.get()
    assert (source.tender_id, source.portal) == (tender.pk, "EGP")
    assert source.raw_json["source"] == "manual"
    documents = Document.objects.filter(tender=tender)
    assert sorted(d.sha256 for d in documents) == sorted(
        sha256_hex(f.data) for f in (NOTICE, PACK)
    )
    for document in documents:
        assert document.portal == "EGP"
        assert document.storage_key.startswith("docs/egp/")
        assert store.get(document.storage_key) in (NOTICE.data, PACK.data)
    assert (result.stored, result.already_had) == (2, 1)
    assert len(objects(s3)) == 2

    # The same files again, with one more: the tender is updated, nothing is stored twice.
    addendum = IntakeFile("Addendum 1.pdf", b"%PDF-1.7 addendum")
    again = take_in(intake(NOTICE, PACK, addendum, title="Lining of a canal"), store)
    assert (again.tender_id, again.created) == (tender.pk, False)
    assert (again.stored, again.already_had) == (1, 2)
    assert Tender.objects.get().title == "Lining of a canal"
    assert Document.objects.count() == 3
    assert len(objects(s3)) == 3
    assert TenderSource.objects.count() == 1


def test_an_intake_updates_the_tender_the_adapter_recorded(store: ObjectStore) -> None:
    tender_id, _ = store_tender(listed())

    result = take_in(intake(egp_tender_id=str(WORKS)), store)

    assert (result.tender_id, result.created) == (tender_id, False)
    assert Tender.objects.count() == 1
    source = TenderSource.objects.get()
    assert source.portal_key == str(WORKS)
    assert source.raw_json["source"] == "manual"
    assert (
        source.raw_json["list"]["tenderdetailid"] == WORKS
    )  # the adapter's record stays
    assert Document.objects.filter(tender_id=tender_id).count() == 2


def test_an_intake_by_reference_finds_the_tender_the_adapter_recorded(
    store: ObjectStore,
) -> None:
    tender_id, _ = store_tender(listed())
    result = take_in(intake(tender_ref="nira / 913 / 0463 / 2026-27"), store)
    assert (result.tender_id, result.created) == (tender_id, False)
    assert TenderSource.objects.get().portal_key == str(WORKS)


@pytest.mark.parametrize("missing", [None, "", "   ", "/ - ."])
def test_an_intake_without_a_tender_reference_is_refused(
    store: ObjectStore, s3: S3Client, missing: str | None
) -> None:
    with pytest.raises(IntakeRefused, match="tender reference") as refused:
        take_in(intake(tender_ref=missing), store)
    assert "e-GP" in str(refused.value)  # says where to find it
    assert Tender.objects.count() == Document.objects.count() == 0
    assert objects(s3) == []


def test_the_tender_keeps_its_added_by_hand_mark_and_who_supplied_it(
    store: ObjectStore,
) -> None:
    first = take_in(intake(supplied_by="bid-manager"), store)
    take_in(intake(IntakeFile("Addendum.pdf", b"%PDF add"), supplied_by="owner"), store)

    mark = manual_mark(first.tender_id)
    assert mark is not None
    assert mark.supplied_by == ("bid-manager", "owner")
    assert mark.first_at <= mark.last_at
    assert mark.seen_by_adapter_at is None
    # And in the tender's history, by who supplied the files.
    rows = AuditLog.objects.filter(details__tender_id=first.tender_id)
    assert {r.actor for r in rows if r.action == "DOWNLOAD"} == {"bid-manager", "owner"}


def test_a_tender_the_adapter_found_alone_has_no_mark() -> None:
    tender_id, _ = store_tender(listed())
    assert manual_mark(tender_id) is None


def test_intake_never_opens_egpkenya(
    store: ObjectStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    looked_up: list[str] = []
    resolve = socket.getaddrinfo

    def only_this_machine(host: Any, *args: Any, **kwargs: Any) -> Any:
        looked_up.append(str(host))
        if str(host) not in ("127.0.0.1", "localhost", "::1"):
            raise AssertionError(f"intake looked up {host}")
        return resolve(host, *args, **kwargs)

    def no_browser(*_: Any, **__: Any) -> None:
        raise AssertionError("intake started a browser")

    monkeypatch.setattr(socket, "getaddrinfo", only_this_machine)
    monkeypatch.setattr("playwright.async_api.async_playwright", no_browser)
    monkeypatch.setattr("tenderscout.portals.engine.crawl", no_browser)

    take_in(intake(egp_tender_id=str(WORKS)), store)

    assert not any("egpkenya" in host for host in looked_up)
    source = TenderSource.objects.get()
    assert source.portal_url is None  # no address of the portal is made up either


# --- which tender the files belong to -------------------------------------------------------------
def test_a_tender_id_of_another_reference_is_refused(store: ObjectStore) -> None:
    store_tender(listed())
    with pytest.raises(IntakeRefused, match="another reference"):
        take_in(intake(tender_ref="OTHER/1/2026", egp_tender_id=str(WORKS)), store)
    assert Document.objects.count() == 0


def test_a_reference_two_tenders_share_needs_the_tender_id(store: ObjectStore) -> None:
    store_tender(listed())
    second, _ = store_tender(listed(portal_key="99999", pe_name="ANOTHER BODY"))
    with pytest.raises(IntakeRefused, match="Tender ID"):
        take_in(intake(), store)
    assert take_in(intake(egp_tender_id="99999"), store).tender_id == second


def test_the_tender_id_may_come_later(store: ObjectStore) -> None:
    first = take_in(intake(), store)
    second = take_in(intake(egp_tender_id=str(WORKS)), store)
    assert (second.tender_id, second.created) == (first.tender_id, False)
    assert TenderSource.objects.get().portal_key == str(WORKS)


def test_the_portals_title_is_not_replaced(store: ObjectStore) -> None:
    tender_id, _ = store_tender(listed())
    take_in(intake(title="typed by hand"), store)
    assert Tender.objects.get(pk=tender_id).title == listed().title


# --- who supplied the files -----------------------------------------------------------------------
@pytest.mark.parametrize(
    "who", ["someone@example.org", "Jane Doe", "+254700000000", "", "x" * 40]
)
def test_who_is_a_role_or_short_handle_never_contact_details(
    store: ObjectStore, who: str
) -> None:
    with pytest.raises(IntakeRefused, match="role or short handle"):
        take_in(intake(supplied_by=who), store)
    assert Tender.objects.count() == 0


# --- the files are untrusted ----------------------------------------------------------------------
def test_an_intake_without_files_is_refused(store: ObjectStore) -> None:
    with pytest.raises(IntakeRefused, match="no files"):
        take_in(replace(intake(), files=()), store)


def test_an_empty_file_is_refused(store: ObjectStore) -> None:
    with pytest.raises(IntakeRefused, match="empty.pdf.*empty"):
        take_in(intake(NOTICE, IntakeFile("empty.pdf", b"")), store)
    assert Tender.objects.count() == 0


def test_files_over_the_size_limit_together_are_refused(
    store: ObjectStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(manual, "MAX_BYTES", 10)
    files = [IntakeFile("a.pdf", b"x" * 6), IntakeFile("b.pdf", b"y" * 5)]
    with pytest.raises(IntakeRefused, match="larger than"):
        take_in(intake(*files), store)
    assert Tender.objects.count() == 0


def test_the_limits_are_those_of_an_archive() -> None:
    assert (manual.MAX_BYTES, manual.MAX_FILES) == (200 * 1024 * 1024, 500)  # §6.3


def test_too_many_files_are_refused(
    store: ObjectStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(manual, "MAX_FILES", 2)
    files = [IntakeFile(f"{i}.pdf", bytes([i + 1])) for i in range(3)]
    with pytest.raises(IntakeRefused, match="at most 2 files"):
        take_in(intake(*files), store)


def test_a_file_name_is_kept_as_text_only(store: ObjectStore) -> None:
    odd = IntakeFile("../../etc/pass\u0000wd\n.PDF", b"%PDF odd")
    result = take_in(intake(odd), store)
    document = Document.objects.get(tender_id=result.tender_id)
    assert document.storage_key.endswith(f"/{sha256_hex(odd.data)}.pdf")
    assert document.title == "pass_wd_.PDF"


# --- when the adapter later sees the same tender --------------------------------------------------
def test_the_adapter_keeps_the_mark_when_it_sees_the_tender(
    store: ObjectStore,
) -> None:
    result = take_in(intake(egp_tender_id=str(WORKS)), store)

    tender_id, created = store_tender(listed())

    assert (tender_id, created) == (result.tender_id, False)
    tender = Tender.objects.get()
    assert (tender.title, tender.closing_at) == (listed().title, listed().close_at)
    source = TenderSource.objects.get()
    assert source.raw_json["source"] == "manual"
    assert source.raw_json["list"]["tenderdetailid"] == WORKS
    mark = manual_mark(tender_id)
    assert mark is not None
    assert mark.supplied_by == ("bid-manager",)
    seen = mark.seen_by_adapter_at
    assert seen is not None
    # Said once in the audit log, and the first time is kept.
    store_tender(listed())
    assert manual_mark(tender_id).seen_by_adapter_at == seen  # type: ignore[union-attr]
    rows = AuditLog.objects.filter(action="CRAWL", entity_id=str(tender_id))
    assert [r.details.get("manual_mark") for r in rows.order_by("id")] == [
        None,
        "kept",
        "kept",
    ]


def test_the_adapter_takes_over_a_tender_given_by_reference_only(
    store: ObjectStore,
) -> None:
    result = take_in(intake(), store)
    assert TenderSource.objects.get().portal_key.startswith("ref:")

    tender_id, created = store_tender(listed())

    assert (tender_id, created) == (result.tender_id, False)
    assert Tender.objects.count() == 1
    source = TenderSource.objects.get()
    assert source.portal_key == str(WORKS)
    assert manual_mark(tender_id) is not None
    assert Document.objects.filter(tender_id=tender_id).count() == 2


def test_another_tender_with_another_reference_is_not_taken_over(
    store: ObjectStore,
) -> None:
    take_in(intake(tender_ref="OTHER/1/2026"), store)
    tender_id, created = store_tender(listed())
    assert created
    assert manual_mark(tender_id) is None
    assert Tender.objects.count() == 2
