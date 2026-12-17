"""The rest of the bundle: notice, summary, draft, addenda and version (§13.6)."""

from __future__ import annotations

import io
import json
from datetime import UTC, datetime, timedelta

import pymupdf
import pytest
from django.utils import timezone

from common.storage import ObjectStore
from tenderscout.db.models import (
    EligibilityAssessment,
    ProcessingLedger,
    Tender,
    TenderBundle,
    TenderSource,
)
from tenderscout.packs import build_bundle
from tenderscout.packs.notice import Notice
from tests.packs.conftest import MADE_PDF
from tests.packs.tenders import (
    REF,
    egp_file,
    egp_notice,
    egp_tender,
    full_zip,
    ippms,
    stored_row,
)

pytestmark = [pytest.mark.fr("FR-031"), pytest.mark.django_db]


def readme(store: ObjectStore, tender: Tender) -> str:
    return full_zip(store, build_bundle(tender.pk, store))["00_README.html"].decode()


# --- the notice ---------------------------------------------------------------------------------
def test_egp_gives_its_saved_page_and_the_captured_data(
    store: ObjectStore, notice_html: list[str]
) -> None:
    tender = egp_tender()
    egp_notice(store, tender, b"%PDF notice page")
    files = full_zip(store, build_bundle(tender.pk, store))
    assert files["02_Portal_Notice/Notice_EGP.pdf"] == b"%PDF notice page"
    data = json.loads(files["02_Portal_Notice/Notice_EGP.json"])
    assert data["notice"] == {"sourceOfFund": "GoK"}
    assert notice_html == []  # nothing had to be made


def test_ppip_has_no_page_so_a_pdf_is_made_from_its_data(
    store: ObjectStore, notice_html: list[str]
) -> None:
    files = full_zip(store, build_bundle(ippms(store).pk, store))
    assert files["02_Portal_Notice/Notice_PPIP.pdf"] == MADE_PDF
    assert json.loads(files["02_Portal_Notice/Notice_PPIP.json"])["id"] == 315889
    [page] = notice_html
    assert "Made by TenderScout from the data captured on PPIP" in page
    assert "LION PLACE WESTLANDS-1ST FLOOR" in page


def test_the_pdf_is_really_made(store: ObjectStore) -> None:
    """With LibreOffice, and a title that tries to be HTML."""
    title = "Records <img src='http://127.0.0.1:9/x.png'> system"
    files = full_zip(store, build_bundle(ippms(store, title=title).pk, store))
    data = io.BytesIO(files["02_Portal_Notice/Notice_PPIP.pdf"])
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        text = " ".join(" ".join(page.get_text().split()) for page in pdf)
    assert "LION PLACE" in text
    assert "<img src=" in text


def test_a_tender_given_by_hand_may_have_no_notice(store: ObjectStore) -> None:
    tender = egp_tender()
    mark = {"source": "manual", "manual": {"intakes": [{"supplied_by": "bid-manager"}]}}
    TenderSource.objects.update(raw_json=mark, portal_key="ref:KEN1", portal_url=None)
    files = full_zip(store, build_bundle(tender.pk, store))
    assert not [name for name in files if name.startswith("02_")]
    html = files["00_README.html"].decode()
    assert "bid-manager" not in html
    assert "Tenders → Active → search by KEN/1" in html


def test_every_filled_in_field_is_shown_in_words() -> None:
    record = {
        "pe": {"name": "KRA", "created_at": "2020"},
        "bidEvaluationType": "Grand total wise",
        "isJointVentureApplicable": False,
        "resCategory": ["Youth", "Women"],
        "lots": [{"no": 1}, {"no": 2}],
        "tender_fee": 0,
        "venue": None,
        "bidSecurityAmount": "-",
        "documents": [{"id": 1}],
    }
    assert Notice("EGP", "1", None, record).fields == [
        ("Bid evaluation type", "Grand total wise"),
        ("Is joint venture applicable", "no"),
        ("Tender fee", "0"),
        ("Pe: name", "KRA"),
        ("Res category", "Youth, Women"),
        ("Lots 1: no", "1"),
        ("Lots 2: no", "2"),
    ]


# --- the summary --------------------------------------------------------------------------------
@pytest.mark.usefixtures("notice_html")
def test_the_readme_gives_link_fields_dates_and_verdict(store: ObjectStore) -> None:
    tender = ippms(store)
    EligibilityAssessment.objects.create(tender=tender, verdict="NOT_ELIGIBLE")
    EligibilityAssessment.objects.create(
        tender=tender, verdict="ELIGIBLE_WITH_GAPS", summary="Tax certificate runs out"
    )
    html = readme(store, tender)
    for text in (
        'href="https://tenders.go.ke/tenders"',
        "ORPP/OT/02/2026-2027",
        "Office of the Registrar of Political Parties",
        "Open Tender",
        "Consultancy Services",
        "Thu 17 Dec 2026 11:00",
        "LION PLACE WESTLANDS-1ST FLOOR",
        "Eligible with gaps",
        "Tax certificate runs out",
    ):
        assert text in html
    assert "Not eligible" not in html  # only the newest


@pytest.mark.usefixtures("notice_html")
def test_the_egp_link_comes_with_the_tender_id(store: ObjectStore) -> None:
    html = readme(store, egp_tender())
    assert 'href="https://egpkenya.go.ke/#/notice/40448"' in html
    assert "Tender ID 40448" in html
    assert "Not assessed yet" in html
    assert "date missing" in html


@pytest.mark.usefixtures("notice_html")
def test_words_of_the_portal_are_never_html(store: ObjectStore) -> None:
    tender = egp_tender(title="<script>alert(1)</script>")
    TenderSource.objects.update(
        portal_url="javascript:alert(1)",
        raw_json={"list": {"note": "<b>bold</b>", "<i>key</i>": 1}},
    )
    egp_file(store, tender, "document:v1", b"x", "<img src=x>.pdf")
    html = readme(store, tender)
    for bad in ("<script>", "javascript:", "<b>bold", "<i>key", "<img"):
        assert bad not in html
    assert "&lt;b&gt;bold&lt;/b&gt;" in html


# --- version, draft, addenda, storage -----------------------------------------------------------
@pytest.mark.usefixtures("notice_html")
def test_the_bundle_has_the_version_of_the_evaluation(store: ObjectStore) -> None:
    tender = ippms(store)
    first = build_bundle(tender.pk, store).row
    assert build_bundle(tender.pk, store).row.pk == first.pk  # made again, not twice
    now = timezone.now()
    ProcessingLedger.objects.create(
        tender=tender,
        fingerprint="a" * 64,
        first_evaluated_at=now,
        last_evaluated_at=now,
        evaluations=2,
    )
    row = build_bundle(tender.pk, store).row
    versions = TenderBundle.objects.order_by("version").values_list(
        "version", flat=True
    )
    assert list(versions) == [1, 2]
    folder = f"bundles/{tender.pk}/v2"
    assert row.bundle_zip_key == f"{folder}/{REF}_TenderBundle.zip"
    assert row.requirements_xlsx_key == f"{folder}/requirements_{REF}.xlsx"


@pytest.mark.usefixtures("notice_html")
def test_the_stored_zips_carry_their_sha256(store: ObjectStore) -> None:
    row = build_bundle(ippms(store).pk, store).row
    for key in (row.portal_docs_zip_key, row.bundle_zip_key):
        assert key is not None
        assert len(store.sha256_of(key)) == 64


@pytest.mark.usefixtures("notice_html")
def test_a_draft_of_this_version_is_in_the_bundle(store: ObjectStore) -> None:
    tender = ippms(store)
    key = f"packs/{tender.pk}/v1/TechBiz_Bid_Draft_{REF}.docx"
    store.put(key, b"draft", "application/octet-stream")
    TenderBundle.objects.create(tender=tender, version=1, draft_key=key)
    files = full_zip(store, build_bundle(tender.pk, store))
    assert files[f"03_Draft/TechBiz_Bid_Draft_{REF}_v1.docx"] == b"draft"
    assert stored_row(tender).draft_key == key


@pytest.mark.usefixtures("notice_html")
def test_addenda_are_in_the_order_received(store: ObjectStore) -> None:
    tender = egp_tender()
    start = datetime(2026, 12, 1, tzinfo=UTC)
    for number, day in ((1, 5), (2, 3)):
        data = f"addendum {number}".encode()
        row = egp_file(store, tender, f"attachment-{number}:v1", data, f"A{number}.pdf")
        row.doc_type = "ADDENDUM"
        row.downloaded_at = start + timedelta(days=day)
        row.save()
    files = full_zip(store, build_bundle(tender.pk, store))
    addenda = [name for name in files if name.startswith("05_")]
    assert addenda == ["05_Addenda/01_A2.pdf", "05_Addenda/02_A1.pdf"]
