"""Object keys follow the storage layout of blueprint §7. The bucket (S3_BUCKET, `tenderscout`)
is the layout's root folder, so keys start at docs/, notices/, packs/ and so on (ADR 0008)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from common import storage_keys as keys

pytestmark = pytest.mark.fr("FR-003")

SHA = "a" * 64


def test_document_key_follows_layout() -> None:
    assert keys.document(
        portal="PPIP", year=2026, tender_id=42, sha256=SHA, ext="pdf"
    ) == (f"docs/ppip/2026/42/{SHA}.pdf")
    assert keys.document(
        portal="egp", year=2025, tender_id=7, sha256=SHA, ext=".DOCX"
    ) == (f"docs/egp/2025/7/{SHA}.docx")


def test_notice_key_uses_utc_timestamp() -> None:
    eat = timezone(timedelta(hours=3))
    taken = datetime(2026, 12, 15, 0, 15, 30, tzinfo=eat)
    assert keys.notice(portal="EGP", tender_id=42, taken_at=taken) == (
        "notices/egp/42/20261214T211530Z.pdf"
    )


def test_notice_key_refuses_naive_time() -> None:
    with pytest.raises(ValueError, match="timezone"):
        keys.notice(portal="EGP", tender_id=42, taken_at=datetime(2026, 12, 15))


def test_portfolio_key_follows_layout() -> None:
    assert keys.portfolio(repo="crm-app", sha256=SHA, ext="png") == (
        f"portfolio/crm-app/{SHA}.png"
    )
    with pytest.raises(ValueError, match="ext"):
        keys.portfolio(repo="crm-app", sha256=SHA, ext="exe")


def test_pack_key_follows_layout() -> None:
    assert keys.pack(tender_id=42, version=2, ref="KRA-001-2026") == (
        "packs/42/v2/TechBiz_Bid_Draft_KRA-001-2026.docx"
    )


def test_bundle_keys_follow_layout() -> None:
    assert keys.portal_documents_zip(tender_id=42, version=1, ref="KRA-001") == (
        "bundles/42/v1/KRA-001_Portal_Documents.zip"
    )
    assert keys.tender_bundle_zip(tender_id=42, version=1, ref="KRA-001") == (
        "bundles/42/v1/KRA-001_TenderBundle.zip"
    )


def test_letter_key_follows_layout() -> None:
    assert keys.clarification_letter(tender_id=42, ref="KRA-001") == (
        "letters/42/Clarification_Request_KRA-001.docx"
    )


def test_board_keys_follow_layout() -> None:
    day = date(2026, 12, 15)
    assert keys.deadline_board_xlsx(day) == (
        "boards/2026-12-15/Deadline_Board_2026-12-15.xlsx"
    )
    assert keys.deadline_board_ics(day) == "boards/2026-12-15/TenderScout_Deadlines.ics"


def test_run_and_ocds_keys_follow_layout() -> None:
    assert keys.run_file(run_id=9, name="har.zip") == "runs/9/har.zip"
    assert keys.run_file(run_id=9, name="list-p1.png") == "runs/9/list-p1.png"
    assert keys.ocds(financial_year="2025-26") == "ocds/2025-26.json"
    assert keys.ocds(financial_year="2025-26", gzipped=True) == "ocds/2025-26.json.gz"


def test_tender_reference_cannot_add_folders() -> None:
    # Real references hold slashes: AFA/732/RFQ/0078/2026-27 (blueprint §4.1).
    key = keys.pack(tender_id=1, version=1, ref="AFA/732/RFQ/0078/2026-27")
    assert key == "packs/1/v1/TechBiz_Bid_Draft_AFA_732_RFQ_0078_2026-27.docx"
    assert keys.clarification_letter(tender_id=1, ref="../../etc passwd") == (
        "letters/1/Clarification_Request_etc_passwd.docx"
    )


@pytest.mark.parametrize(
    ("call", "message"),
    [
        (lambda: keys.document("KENYA", 2026, 1, SHA, "pdf"), "portal"),
        (lambda: keys.document("PPIP", 2026, 1, "abc", "pdf"), "sha256"),
        (lambda: keys.document("PPIP", 2026, 1, SHA.upper(), "pdf"), "sha256"),
        (lambda: keys.document("PPIP", 2026, 0, SHA, "pdf"), "tender_id"),
        (lambda: keys.document("PPIP", 99, 1, SHA, "pdf"), "year"),
        (lambda: keys.document("PPIP", 2026, 1, SHA, "p/df"), "ext"),
        (lambda: keys.pack(1, 0, "REF"), "version"),
        (lambda: keys.pack(1, 1, "///"), "ref"),
        (lambda: keys.run_file(1, "../x"), "name"),
        (lambda: keys.ocds("2025/26"), "financial_year"),
        (lambda: keys.portfolio("", SHA, "png"), "repo"),
    ],
)
def test_bad_parts_are_refused(call: object, message: str) -> None:
    assert callable(call)
    with pytest.raises(ValueError, match=message):
        call()


def test_utc_input_is_kept() -> None:
    taken = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
    assert keys.notice("PPIP", 3, taken) == "notices/ppip/3/20260102T030405Z.pdf"
