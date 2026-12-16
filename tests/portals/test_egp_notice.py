"""What is kept of an e-GP notice: the PDF of its page, and its dates, category and method as facts
whose source is the notice page (§6.2.3 step 3, §7.1)."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from tenderscout.db.models import (
    Document,
    Notification,
    OpenQuestion,
    SourceCitation,
    Tender,
    TenderFact,
    TenderSource,
)
from tenderscout.portals.egp.adapter import active_work
from tests.portals.conftest import Crawler
from tests.portals.egp_site import WORKS, EgpSite
from tests.portals.site import as_json

pytestmark = [pytest.mark.fr("FR-011"), pytest.mark.usefixtures("virtual_display")]

NAIROBI = ZoneInfo("Africa/Nairobi")


def read(crawler: Crawler) -> Any:
    return crawler(active_work(lambda s: s.portal_key == str(WORKS)), portal="EGP")


def facts() -> dict[str, tuple[Any, str]]:
    rows = TenderFact.objects.filter(source_kind="PORTAL_NOTICE")
    return {f.key: (f.value, f.state) for f in rows}


# --- the PDF ------------------------------------------------------------------------------------
def test_the_notice_page_is_saved_as_a_pdf_once(crawler: Crawler, egp: EgpSite) -> None:
    read(crawler)
    read(crawler)

    document = Document.objects.get(doc_type="NOTICE")
    tender = Tender.objects.get()
    assert document.tender == tender
    assert document.portal == "EGP"
    assert document.storage_key.startswith(f"notices/egp/{tender.pk}/")
    assert document.storage_key.endswith(".pdf")
    assert "/tender/before-view-tender-notice/41495/" in (document.source_url or "")
    data = crawler.store.get(document.storage_key)
    assert data.startswith(b"%PDF-")
    assert len(data) > 5000  # a page with text, not an empty sheet


# --- the tender record --------------------------------------------------------------------------
def test_the_tender_takes_its_details_from_the_notice(
    crawler: Crawler, egp: EgpSite
) -> None:
    # The list still shows the old closing date; the notice page is the main source.
    egp.rows[0] = egp.rows[0] | {"bidsubmissionenddate": "20/12/2026 12:00:00"}
    run = read(crawler)

    assert run.tenders_new == 1
    row = Tender.objects.get()
    assert row.tender_ref == "NIRA/913/0463/2026-27"
    assert (row.category, row.method) == ("Works", "Open Tender")
    assert row.published_at == datetime(2026, 12, 15, 20, 0, tzinfo=NAIROBI)
    assert row.clarification_deadline == datetime(2026, 12, 22, 15, 30, tzinfo=NAIROBI)
    assert row.closing_at == datetime(2026, 12, 28, 12, 0, tzinfo=NAIROBI)
    assert row.opening_at == datetime(2026, 12, 28, 12, 10, tzinfo=NAIROBI)
    assert row.bid_validity_days == 175
    assert row.envelope_type == "Single"
    assert row.tech_eval_method == "Yes/ No Basis"
    assert (row.is_agpo, row.agpo_group) == (True, "Youth")
    assert row.tender_security_text == "Not applicable"
    assert row.performance_security_text == "Applicable: 1%"
    assert row.pe is not None
    assert row.pe.name == "NATIONAL IRRIGATION AUTHORITY"
    source = TenderSource.objects.get()
    assert (source.portal, source.portal_key) == ("EGP", "41495")
    assert source.raw_json["list"]["tenderdetailid"] == 41495
    assert source.raw_json["notice"]["bidEvaluationType"] == "Grand total wise"
    assert "contactPerson" not in source.raw_json["notice"]


# --- facts --------------------------------------------------------------------------------------
def test_dates_category_and_method_are_facts_from_the_notice_page(
    crawler: Crawler, egp: EgpSite
) -> None:
    read(crawler)

    assert facts() == {
        "closing_at": ("2026-12-28T12:00:00+03:00", "STATED"),
        "opening_at": ("2026-12-28T12:10:00+03:00", "STATED"),
        "clarification_deadline": ("2026-12-22T15:30:00+03:00", "STATED"),
        "category": ("Works", "STATED"),
        "method": ("Open Tender", "STATED"),
    }
    notice_pdf = Document.objects.get(doc_type="NOTICE")
    cited = {
        c.fact.key: (c.snippet, c.match)
        for c in SourceCitation.objects.filter(document=notice_pdf)
        if c.fact is not None
    }
    assert set(cited) == set(facts())
    assert cited["closing_at"] == (
        "Tender Submission End Date & Time : 28/12/2026 12:00",
        "EXACT",
    )
    # Only an addendum is stronger (§7.1); which value counts is decided in FR-072.
    assert set(TenderFact.objects.values_list("precedence", "is_chosen")) == {
        (2, False)
    }
    assert OpenQuestion.objects.count() == 0


def test_reading_the_notice_again_updates_its_facts_and_adds_none(
    crawler: Crawler, egp: EgpSite
) -> None:
    read(crawler)
    changed = egp.notices[WORKS]["respData"]
    changed["bidSubmissionEndDateTime"] = "2027-01-08T12:00:00"
    read(crawler)

    assert len(facts()) == TenderFact.objects.count() == 5
    assert facts()["closing_at"][0] == "2027-01-08T12:00:00+03:00"
    assert SourceCitation.objects.count() == 5
    citation = SourceCitation.objects.get(fact__key="closing_at")
    assert citation.snippet.endswith("08/01/2027 12:00")
    assert citation.document == Document.objects.filter(doc_type="NOTICE").latest("id")
    assert Tender.objects.get().closing_at == datetime(2027, 1, 8, 12, tzinfo=NAIROBI)


@pytest.mark.parametrize("listed", ["28/12/2026 12:00:00", None])
def test_a_notice_with_no_closing_date_is_flagged_never_dropped(
    crawler: Crawler, egp: EgpSite, listed: str | None
) -> None:
    egp.rows[0] = egp.rows[0] | {"bidsubmissionenddate": listed}
    egp.notices[WORKS]["respData"]["bidSubmissionEndDateTime"] = None

    run = read(crawler)
    read(crawler)

    assert run.status == "SUCCEEDED"
    row = Tender.objects.get()
    # The list's date is the portal's too: better than none, and the question stays open.
    expected = datetime(2026, 12, 28, 12, tzinfo=NAIROBI) if listed else None
    assert row.closing_at == expected
    assert facts()["closing_at"] == (None, "NOT_STATED")
    question = OpenQuestion.objects.get()  # asked once, not every night
    assert (question.tender, question.kind) == (row, "MISSING")
    assert (question.fact_key, question.status) == ("closing_at", "OPEN")
    assert Document.objects.filter(doc_type="TENDER_DOCUMENT").count() == 1


def test_the_flag_is_taken_away_when_the_notice_gets_its_date(
    crawler: Crawler, egp: EgpSite
) -> None:
    details = egp.notices[WORKS]["respData"]
    date, details["bidSubmissionEndDateTime"] = (
        details["bidSubmissionEndDateTime"],
        None,
    )
    read(crawler)
    details["bidSubmissionEndDateTime"] = date
    read(crawler)

    assert OpenQuestion.objects.get().status == "ANSWERED"
    assert facts()["closing_at"][1] == "STATED"


def test_an_unreadable_closing_date_is_flagged_and_the_owner_is_told(
    crawler: Crawler, egp: EgpSite
) -> None:
    egp.notices[WORKS]["respData"]["bidSubmissionEndDateTime"] = "28th, at noon"
    run = read(crawler)

    assert run.status == "SUCCEEDED"
    assert OpenQuestion.objects.get().fact_key == "closing_at"
    alert = Notification.objects.filter(template="portal_schema_drift").first()
    assert alert is not None
    assert alert.payload["places"] == [
        "tender 41495: notice.bidSubmissionEndDateTime: not a date"
    ]


# --- the page as backup -------------------------------------------------------------------------
def test_the_page_itself_is_read_when_its_json_is_not_understood(
    crawler: Crawler, egp: EgpSite
) -> None:
    egp.notices[WORKS] = {
        "status": 1,
        "respData": {"pageOnly": egp.notices[WORKS]["respData"]},
    }
    run = read(crawler)

    assert run.status == "SUCCEEDED"
    assert Tender.objects.get().method == "Open Tender"
    assert facts()["closing_at"] == ("2026-12-28T12:00:00+03:00", "STATED")
    assert Notification.objects.filter(template="portal_schema_drift").exists()


def test_a_notice_page_that_says_nothing_halts_the_run(
    crawler: Crawler, egp: EgpSite
) -> None:
    egp.notice_answers = [as_json({"status": 0, "respData": None})]
    run = read(crawler)
    assert run.status == "HALTED"
    assert (run.notes or "").startswith(
        "RESPONSE_SHAPE: /api/tender/get-tender-details"
    )
    assert Tender.objects.count() == 0
