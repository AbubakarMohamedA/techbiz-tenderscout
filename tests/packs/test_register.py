"""The document register in the bundle's README: TD-IDs with SHA-256 (§13.5, §13.6)."""

from __future__ import annotations

import re

import pytest

from common.storage import ObjectStore, sha256_hex
from tenderscout.db.models import Document, TenderSource
from tenderscout.packs import build_bundle
from tests.packs.tenders import (
    NOTICE_NAME,
    RFP_NAME,
    egp_file,
    egp_notice,
    egp_tender,
    full_zip,
    ippms,
    ppip_tender,
    zipped,
)
from tests.portals import ppip_data

pytestmark = [
    pytest.mark.fr("FR-031"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("notice_html"),
]


def rows(html: str) -> dict[str, str]:
    """The register's rows by their first cell."""
    table = html.split("<h2>Document register</h2>")[1].split("</table>")[0]
    return dict(re.findall(r"<tr>\s*<td>(.*?)</td>(.*?)</tr>", table, re.DOTALL))


def test_the_readme_lists_td_ids_with_sha256(store: ObjectStore) -> None:
    tender = ippms(store)
    Document.objects.filter(doc_type="TENDER_DOCUMENT").update(pages=51)
    bundle = build_bundle(tender.pk, store)
    register = rows(full_zip(store, bundle)["00_README.html"].decode())
    assert list(register) == ["TD-1", "TD-2"]
    assert NOTICE_NAME in register["TD-1"]
    assert sha256_hex(b"%PDF the notice") in register["TD-1"]
    assert RFP_NAME in register["TD-2"]
    assert sha256_hex(b"%PDF the RFP") in register["TD-2"]
    assert "<td>51</td>" in register["TD-2"]


def test_files_inside_a_zip_get_sub_ids(store: ObjectStore) -> None:
    inner = {"Forms/Form 1.xlsx": b"form", "ToR.pdf": b"%PDF tor"}
    tender = egp_tender()
    egp_file(store, tender, "attachment-1:v1", b"%PDF x", "x.pdf")
    egp_file(store, tender, "document:v1", zipped(inner), "pack.zip")
    bundle = build_bundle(tender.pk, store)
    register = rows(full_zip(store, bundle)["00_README.html"].decode())
    assert list(register) == ["TD-1", "TD-2", "TD-2.1", "TD-2.2"]
    assert "Forms/Form 1.xlsx" in register["TD-2.1"]
    assert sha256_hex(b"form") in register["TD-2.1"]
    assert bundle.register.label(sha256_hex(b"%PDF tor")) == "TD-2.2"
    assert bundle.register.label("f" * 64) is None


def test_a_zip_that_cannot_be_opened_is_kept_and_says_so(store: ObjectStore) -> None:
    tender = egp_tender()
    data = zipped({"../outside.txt": b"x"})
    egp_file(store, tender, "document:v1", data, "pack.zip")
    files = full_zip(store, build_bundle(tender.pk, store))
    assert files["01_Portal_Documents/01_pack.zip"] == data
    register = rows(files["00_README.html"].decode())
    assert list(register) == ["TD-1"]
    assert "Its contents could not be listed" in register["TD-1"]


def test_the_saved_notice_page_is_in_the_register(store: ObjectStore) -> None:
    tender = egp_tender()
    page = egp_notice(store, tender, b"%PDF notice page")
    bundle = build_bundle(tender.pk, store)
    register = rows(full_zip(store, bundle)["00_README.html"].decode())
    assert sha256_hex(b"%PDF notice page") in register["Notice"]
    assert bundle.register.label(page.sha256) == "Notice"


def test_listed_files_that_were_not_downloaded_are_named(store: ObjectStore) -> None:
    bundle = build_bundle(ppip_tender().pk, store)
    titles = [d["description"] for d in ppip_data.tender()["documents"]]
    assert bundle.register.missing == tuple(f"PPIP: {title}" for title in titles)
    html = full_zip(store, bundle)["00_README.html"].decode()
    assert "Listed on the portal, but not in this bundle" in html
    assert "1796283208087-TENDER NOTICE" in html


def test_a_record_without_a_file_list_withdraws_nothing(store: ObjectStore) -> None:
    tender = ippms(store)
    TenderSource.objects.update(raw_json={"id": 315889})
    register = build_bundle(tender.pk, store).register
    assert [entry.label for entry in register.files] == ["TD-1", "TD-2"]
    assert (register.replaced, register.missing) == ((), ())


def test_a_replaced_file_is_listed_as_replaced(store: ObjectStore) -> None:
    tender = egp_tender()
    egp_file(store, tender, "document:v1", b"%PDF old", "Tender v1.pdf")
    egp_file(store, tender, "document:v2", b"%PDF new", "Tender v2.pdf")
    html = full_zip(store, build_bundle(tender.pk, store))["00_README.html"].decode()
    assert list(rows(html)) == ["TD-1"]
    gone = html.split("No longer on the portal")[1]
    assert "Tender v1.pdf" in gone
    assert sha256_hex(b"%PDF old") in gone
