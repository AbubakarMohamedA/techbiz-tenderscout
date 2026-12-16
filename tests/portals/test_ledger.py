"""The read-once ledger (§8.4): a tender seen again unchanged is skipped completely; a change runs
only what changed. Nights run in real Chromium against pages from 127.0.0.1."""

from __future__ import annotations

import copy
from dataclasses import replace
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from tenderscout.db.models import (
    AuditLog,
    Document,
    Notification,
    ProcessingLedger,
    Tender,
    TenderSource,
)
from tenderscout.portals import ledger
from tenderscout.portals.egp import adapter as egp_adapter
from tenderscout.portals.ledger import Seen, Snapshot, Verdict
from tenderscout.portals.ppip import adapter as ppip_adapter
from tenderscout.portals.ppip.parse import parse_active_page
from tenderscout.portals.types import TenderStub
from tests.portals.conftest import Clock, Crawler
from tests.portals.egp_site import CATERING, TYRES, WORKS, EgpSite
from tests.portals.ppip_data import IPPMS_DOCS, page_of, tender
from tests.portals.site import Answer, Site, as_json, html

pytestmark = pytest.mark.fr("FR-015")
NAIROBI = ZoneInfo("Africa/Nairobi")
ADDENDUM_URL = "/storage/Documents/1797331031145-addendum-1.pdf"


@pytest.fixture(autouse=True)
def a_little_real_pace(clock: Clock) -> None:
    clock.real_s = 0.12


def everything(_stub: TenderStub) -> bool:
    return True


def pdf(path: str) -> Answer:
    return Answer(b"%PDF-1.7 " + path.encode(), 200, "application/pdf")


class Nights:
    """One PPIP night per answer given; the pipeline is a fake that remembers what it got."""

    def __init__(self, crawler: Crawler, site: Site) -> None:
        self.crawler, self.site = crawler, site
        self.started: list[Verdict] = []
        site.serve("/tenders", html("<div id=app></div>"))

    def serve(self, *pages: list[dict[str, Any]]) -> None:
        self.site.serve(
            ppip_adapter.ACTIVE_TENDERS, *(as_json(page_of(p)) for p in pages)
        )
        for records in pages:
            for record in records:
                for path in file_paths(record):
                    self.site.serve(path, pdf(path))

    def night(self) -> None:
        self.crawler(
            ppip_adapter.active_work(None, everything, pipeline=self.started.append)
        )

    def file_hits(self) -> int:
        return sum(1 for p in self.site.hits if p.startswith("/storage/"))


def file_paths(record: dict[str, Any]) -> list[str]:
    paths = [d["url"] for d in record["documents"]]
    for addendum in record.get("addenda") or []:
        paths += [d["url"] for d in addendum.get("documents") or []]
    return paths


@pytest.fixture
def nights(crawler: Crawler, site: Site) -> Nights:
    return Nights(crawler, site)


def with_addendum(record: dict[str, Any], closing: str | None = None) -> dict[str, Any]:
    changed = copy.deepcopy(record)
    changed["addenda"] = [
        {
            "id": 37999,
            "title": "ADDENDUM NO. 1",
            "tender_id": record["id"],
            "new_closing_date": closing,
            "documents": [
                {
                    "id": 1659999,
                    "description": "ADDENDUM NO. 1",
                    "url": ADDENDUM_URL,
                    "documentable_type": "Addendum",
                }
            ],
        }
    ]
    if closing:
        changed["close_at"] = closing
    return changed


def messages(template: str) -> list[Notification]:
    return list(Notification.objects.filter(template=template).order_by("id"))


def downloads() -> int:
    return AuditLog.objects.filter(action="DOWNLOAD").count()


# --- the listed tests -------------------------------------------------------------------------
def test_unchanged_fingerprint_means_no_download_no_llm_call_no_message(
    nights: Nights,
) -> None:
    record = tender()
    nights.serve([record], [copy.deepcopy(record)])
    nights.night()
    hits, saved = nights.file_hits(), downloads()
    assert [v.seen for v in nights.started] == [Seen.NEW]
    entry = ProcessingLedger.objects.get()

    nights.night()

    assert len(nights.started) == 1  # the pipeline (Claude's work) was not started
    assert nights.file_hits() == hits == len(IPPMS_DOCS)
    assert downloads() == saved
    assert not Notification.objects.exists()
    again = ProcessingLedger.objects.get()
    assert (again.fingerprint, again.evaluations, again.last_evaluated_at) == (
        entry.fingerprint,
        1,
        entry.last_evaluated_at,
    )


def test_new_addendum_downloads_only_new_files_and_queues_an_updated_message(
    nights: Nights, site: Site
) -> None:
    record = tender()
    nights.serve([record], [with_addendum(record, "2026-12-23 11:00:00")])
    nights.night()
    before = {p: site.count(p) for p in IPPMS_DOCS.values()}

    nights.night()

    assert {p: site.count(p) for p in IPPMS_DOCS.values()} == before
    assert site.count(ADDENDUM_URL) == 1
    added = Document.objects.get(portal_doc_id="1659999")
    assert added.doc_type == "ADDENDUM"
    entry = ProcessingLedger.objects.get()
    assert entry.evaluations == 2
    assert [(v.seen, v.pack_version) for v in nights.started] == [
        (Seen.NEW, 1),
        (Seen.CHANGED, 2),
    ]
    [updated] = messages("UPDATED")
    assert updated.tender_id == entry.pk
    assert updated.status == "PENDING"
    assert updated.payload["pack_version"] == 2
    changes = {c["what"]: c for c in updated.payload["changes"]}
    assert changes["addenda"]["added"] == ["37999"]
    assert changes["documents"]["added"] == ["1659999"]
    assert changes["closing_at"]["before"] == "2026-12-17T08:00:00+00:00"
    assert changes["closing_at"]["after"] == "2026-12-23T08:00:00+00:00"


def test_cancellation_sends_one_cancelled_message_if_previously_notified(
    nights: Nights,
) -> None:
    record = tender()
    cancelled = record | {"terminated": 1}
    nights.serve([record], [cancelled], [copy.deepcopy(cancelled)])
    nights.night()
    ProcessingLedger.objects.update(last_notified_pack_version=1)
    hits = nights.file_hits()

    nights.night()
    nights.night()

    [message] = messages("CANCELLED")
    assert message.tender_id == Tender.objects.get().pk
    assert message.status == "PENDING"
    assert Tender.objects.get().status == "CANCELLED"
    assert len(nights.started) == 1
    assert nights.file_hits() == hits
    assert not messages("UPDATED")


def test_processing_order_is_soonest_closing_first(nights: Nights, site: Site) -> None:
    closing = {"A": "2026-12-30 10:00:00", "B": "2026-12-20 10:00:00"}
    closing |= {"C": "2026-12-25 10:00:00"}
    records = []
    for number, (name, close_at) in enumerate(closing.items(), start=1):
        record = tender()
        record.update(id=number, ocid=f"ocds-{name}", title=f"System {name}")
        record["close_at"] = close_at
        record["documents"] = [
            record["documents"][0] | {"id": number, "url": f"/storage/{name}.pdf"}
        ]
        records.append(record)
    nights.serve(records)

    nights.night()

    started = [Tender.objects.get(pk=v.tender_id).title for v in nights.started]
    assert started == ["System B", "System C", "System A"]
    fetched = [p for p in site.hits if p.startswith("/storage/")]
    assert fetched == ["/storage/B.pdf", "/storage/C.pdf", "/storage/A.pdf"]


# --- more of §8.4 -------------------------------------------------------------------------------
def stub_of(record: dict[str, Any]) -> TenderStub:
    return parse_active_page(page_of([record])).stubs[0]


def test_the_fingerprint_is_sha256_of_closing_documents_addenda_and_status() -> None:
    record = tender()
    first = Snapshot.of(stub_of(record))
    shuffled = copy.deepcopy(record)
    shuffled["documents"].reverse()

    assert len(first.fingerprint()) == 64
    assert Snapshot.of(stub_of(shuffled)).fingerprint() == first.fingerprint()
    others = [
        record | {"close_at": "2026-12-18 11:00:00"},
        record | {"terminated": 1},
        with_addendum(record),
        record | {"documents": record["documents"][:1]},
    ]
    prints = {Snapshot.of(stub_of(r)).fingerprint() for r in others}
    assert first.fingerprint() not in prints
    assert len(prints) == len(others)


def test_ppip_addenda_and_their_files_are_read_from_the_list() -> None:
    stub = stub_of(with_addendum(tender(), "2026-12-23 11:00:00"))

    assert stub.addenda == ("37999",)
    (link,) = stub.addendum_documents
    assert (link.portal_doc_id, link.url, link.doc_type) == (
        "1659999",
        ADDENDUM_URL,
        "ADDENDUM",
    )


def test_an_egp_list_row_counts_without_the_portals_running_totals() -> None:
    row = {"tenderdetailid": 1, "bidsubmissionenddate": "28/12/2026 12:00:00"}

    def egp(record: dict[str, Any]) -> TenderStub:
        stub = stub_of(tender())
        return TenderStub(
            **{
                **stub.__dict__,
                "portal": "EGP",
                "documents": (),
                "raw": {"list": record},
            }
        )

    same = Snapshot.of(egp(row | {"totalCount": 977})).fingerprint()
    assert same == Snapshot.of(egp(row | {"totalCount": 980})).fingerprint()
    moved = egp(row | {"bidsubmissionenddate": "30/12/2026 12:00:00"})
    assert Snapshot.of(moved).fingerprint() != same


def test_a_moved_closing_date_alone_is_a_change_shown_before_and_after(
    nights: Nights,
) -> None:
    record = tender()
    nights.serve([record], [record | {"close_at": "2026-12-23 11:00:00"}])
    nights.night()

    nights.night()

    [updated] = messages("UPDATED")
    assert updated.payload["changes"] == [
        {
            "what": "closing_at",
            "before": "2026-12-17T08:00:00+00:00",
            "after": "2026-12-23T08:00:00+00:00",
        }
    ]
    assert Tender.objects.get().closing_at == datetime(2026, 12, 23, 11, tzinfo=NAIROBI)


def test_a_cancelled_tender_never_notified_gets_no_message(nights: Nights) -> None:
    record = tender()
    nights.serve([record], [record | {"terminated": 1}])
    nights.night()

    nights.night()

    assert not Notification.objects.exists()
    assert ProcessingLedger.objects.get().evaluations == 1


def test_a_tender_cancelled_before_it_was_ever_evaluated_is_not_processed(
    nights: Nights,
) -> None:
    nights.serve([tender() | {"terminated": 1}])

    nights.night()

    assert not nights.started
    assert nights.file_hits() == 0
    assert not ProcessingLedger.objects.exists()


def test_a_file_that_could_not_be_had_is_tried_again_the_next_night(
    nights: Nights, site: Site
) -> None:
    record = tender()
    nights.serve([record], [copy.deepcopy(record)])
    missing = IPPMS_DOCS["1631168"]
    site.serve(missing, Answer(b"gone", 404, "text/plain"))
    nights.night()
    first = ProcessingLedger.objects.get().fingerprint
    site.serve(missing, pdf(missing))

    nights.night()

    assert site.count(IPPMS_DOCS["1631198"]) == 1
    assert Document.objects.filter(portal_doc_id="1631168").exists()
    assert ProcessingLedger.objects.get().fingerprint != first
    assert [v.seen for v in nights.started] == [Seen.NEW, Seen.CHANGED]
    [updated] = messages("UPDATED")
    assert updated.payload["changes"] == [{"what": "documents", "added": ["1631168"]}]


def test_a_file_that_still_cannot_be_had_changes_nothing(
    nights: Nights, site: Site
) -> None:
    record = tender()
    nights.serve([record], [copy.deepcopy(record)])
    missing = IPPMS_DOCS["1631168"]
    site.serve(missing, Answer(b"gone", 404, "text/plain"))
    nights.night()

    nights.night()

    assert len(nights.started) == 1
    assert ProcessingLedger.objects.get().evaluations == 1
    assert not Notification.objects.exists()


def test_each_evaluation_is_in_the_audit_log_with_what_was_seen(
    nights: Nights,
) -> None:
    record = tender()
    nights.serve([record], [with_addendum(record)])
    nights.night()
    nights.night()

    rows = AuditLog.objects.filter(action="DECISION", entity="processing_ledger")
    details = [r.details for r in rows.order_by("id")]
    assert [d["seen"] for d in details] == ["NEW", "CHANGED"]
    assert details[1]["snapshot"]["addenda"] == ["37999"]
    assert {r.details["tender_id"] for r in rows} == {Tender.objects.get().pk}


@pytest.mark.django_db
def test_a_second_portals_listing_joins_the_tender_without_new_work() -> None:
    from tenderscout.portals.records import store_tender

    ppip = replace(stub_of(tender()), documents=())  # files: see the nights above
    tender_id, _ = store_tender(ppip)
    assert ledger.done(ledger.check(tender_id, ppip)) is not None
    egp = TenderStub(
        **{
            **ppip.__dict__,
            "portal": "EGP",
            "portal_key": "41495",
            "documents": (),
            "raw": {"list": {"tenderdetailid": 41495}},
        }
    )
    joined = ledger.check(tender_id, egp)

    assert joined.seen == Seen.JOINED
    assert ledger.done(joined) is None
    assert ledger.check(tender_id, egp).seen == Seen.UNCHANGED
    assert ledger.check(tender_id, ppip).seen == Seen.UNCHANGED
    assert ProcessingLedger.objects.get().evaluations == 1


def test_soonest_first_puts_tenders_without_a_closing_date_last() -> None:
    snap = Snapshot(None, "OPEN")

    def verdict(number: int, day: int | None) -> Verdict:
        closing = datetime(2026, 12, day, tzinfo=NAIROBI) if day else None
        return Verdict(number, "PPIP", Seen.NEW, snap, closing)

    order = ledger.soonest_first([verdict(1, None), verdict(2, 30), verdict(3, 20)])

    assert [v.tender_id for v in order] == [3, 2, 1]


def test_until_the_pipeline_exists_starting_it_is_only_logged(
    caplog: pytest.LogCaptureFixture,
) -> None:
    ledger.not_built(Verdict(1, "PPIP", Seen.NEW, Snapshot(None, "OPEN"), None))

    assert "task.not_built" in caplog.text


def test_a_change_to_a_tender_published_long_ago_is_still_found(
    nights: Nights, site: Site
) -> None:
    """The list is read newest first and stops at old tenders, but not before it has shown every
    open tender that was evaluated."""

    def listed(name: str, published: str, closing: str) -> dict[str, Any]:
        return tender() | {
            "ocid": f"ocds-{name}",
            "title": f"System {name}",
            "published_at": published,
            "close_at": closing,
            "documents": [],
        }

    since = datetime(2026, 12, 15, tzinfo=NAIROBI)
    old, older = "2026-12-01 00:00:00", "2026-11-01 00:00:00"
    first = listed("other", old, "2099-01-10 10:00:00")
    tracked = listed("tracked", older, "2099-01-10 10:00:00")
    last = listed("last", older, "2099-01-10 10:00:00")
    nights.serve([tracked])
    nights.night()
    moved = tracked | {"close_at": "2099-01-20 10:00:00"}
    pages = [page_of([r], n, last=4) for n, r in enumerate([first, moved, last], 1)]
    site.serve(ppip_adapter.ACTIVE_TENDERS, *(as_json(p) for p in pages))

    nights.crawler(
        ppip_adapter.active_work(since, everything, pipeline=nights.started.append)
    )

    changed = [v for v in nights.started if v.seen == Seen.CHANGED]
    assert [Tender.objects.get(pk=v.tender_id).title for v in changed] == [
        "System tracked"
    ]
    # Page 3 is old and nothing is waited for any more: the reading stops there.
    asked = [r for r in site.requests if r.startswith(ppip_adapter.ACTIVE_TENDERS)]
    assert len(asked) == 1 + 3
    assert not Tender.objects.filter(title="System last").exists()


# --- e-GP: the list row and the notice stand for the files ----------------------------------------
class EgpNights:
    def __init__(self, crawler: Crawler) -> None:
        self.crawler = crawler
        self.started: list[Verdict] = []

    def night(self, *wanted: int) -> None:
        keys = {str(i) for i in wanted}
        work = egp_adapter.active_work(
            lambda s: s.portal_key in keys, pipeline=self.started.append
        )
        self.crawler(work, portal="EGP")


@pytest.fixture
def egp_nights(crawler: Crawler, egp: EgpSite) -> EgpNights:
    return EgpNights(crawler)


@pytest.mark.usefixtures("virtual_display")
def test_an_unchanged_egp_tender_is_not_downloaded_or_processed_again(
    egp_nights: EgpNights, egp: EgpSite
) -> None:
    egp_nights.night(WORKS)
    egp_nights.night(WORKS)

    assert egp.downloaded(WORKS) == 1
    assert [v.seen for v in egp_nights.started] == [Seen.NEW]
    assert not Notification.objects.exists()
    assert Document.objects.filter(doc_type="NOTICE").count() == 1


@pytest.mark.usefixtures("virtual_display")
def test_a_changed_egp_notice_is_processed_again_with_an_updated_message(
    egp_nights: EgpNights, egp: EgpSite
) -> None:
    egp_nights.night(WORKS)
    egp.notices[WORKS]["respData"]["bidSubmissionEndDateTime"] = "2027-01-08T12:00:00"

    egp_nights.night(WORKS)

    assert egp.downloaded(WORKS) == 2
    assert [(v.seen, v.pack_version) for v in egp_nights.started] == [
        (Seen.NEW, 1),
        (Seen.CHANGED, 2),
    ]
    [updated] = messages("UPDATED")
    assert {"what": "listing"} in updated.payload["changes"]


@pytest.mark.usefixtures("virtual_display")
def test_egp_tenders_go_to_the_pipeline_soonest_closing_first(
    egp_nights: EgpNights,
) -> None:
    egp_nights.night(WORKS, TYRES, CATERING)

    keys = [
        TenderSource.objects.get(tender_id=v.tender_id).portal_key
        for v in egp_nights.started
    ]
    assert keys == [str(TYRES), str(CATERING), str(WORKS)]
