"""A file that is infected, or that the scanner cannot scan, is never passed on to people: it is in no
ZIP, and the document register says why (§16, ADR 0052)."""

from __future__ import annotations

import pytest

from common.storage import ObjectStore
from tenderscout.db.models import Document
from tenderscout.packs import build_bundle
from tenderscout.telegram.alert import kept_out_line
from tests.packs.conftest import notice_html, s3, store
from tests.packs.tenders import egp_file, egp_tender, full_zip, portal_zip, zipped
from tests.security.clamd import VIRUS, FakeClamd

__all__ = ["notice_html", "s3", "store"]
pytestmark = [
    pytest.mark.fr("FR-048"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("notice_html"),
]


def test_an_infected_file_is_in_no_zip_and_the_register_says_so(
    store: ObjectStore, clamd: FakeClamd
) -> None:
    tender = egp_tender()
    egp_file(store, tender, "document:v1", b"%PDF clean", "clean.pdf")
    bad = zipped({"Addendum 1.pdf": VIRUS})
    # The scanner of the tests does not unpack: the marker stands in the archive itself too.
    egp_file(store, tender, "attachment-1:v1", bad + VIRUS, "bad.zip")
    Document.objects.update(doc_type="ADDENDUM")
    assert clamd.scanned == []

    bundle = build_bundle(tender.pk, store)

    assert list(portal_zip(store, bundle).values()) == [b"%PDF clean"]
    everything = full_zip(store, bundle)
    assert not [name for name, data in everything.items() if VIRUS in data]
    readme = everything["00_README.html"].decode()
    assert "bad.zip" in readme
    assert "Kept out: the virus scanner found Test.Virus" in readme
    assert kept_out_line(bundle.register) == [
        "⚠ Files kept out by the virus scan: 1 (see the document register)"
    ]


def test_a_file_that_cannot_be_scanned_is_kept_out_and_the_rest_goes_on(
    store: ObjectStore, clamd: FakeClamd
) -> None:
    clamd.reply = b"INSTREAM size limit exceeded. ERROR\0"
    tender = egp_tender()
    egp_file(store, tender, "document:v1", b"%PDF large", "large.pdf")
    bundle = build_bundle(tender.pk, store)
    assert bundle.register.files == ()
    assert bundle.row.portal_docs_zip_key is None
    [entry] = bundle.register.entries
    assert entry.note == "Kept out: the virus scanner could not scan the file."


def test_clean_files_need_no_line(store: ObjectStore, clamd: FakeClamd) -> None:
    tender = egp_tender()
    egp_file(store, tender, "document:v1", b"%PDF clean", "clean.pdf")
    assert kept_out_line(build_bundle(tender.pk, store).register) == []
    assert b"%PDF clean" in clamd.scanned
