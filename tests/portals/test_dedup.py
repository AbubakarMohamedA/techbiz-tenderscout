"""Cross-portal de-duplication (§6.2.4): the same tender on PPIP and e-GP is one `tender` with two
`tender_source` rows. The tenders here are made up."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from tenderscout.db.models import AuditLog, Tender, TenderSource
from tenderscout.portals import dedup
from tenderscout.portals.records import store_tender
from tenderscout.portals.types import TenderStub

pytestmark = [pytest.mark.fr("FR-014"), pytest.mark.django_db]

NAIROBI = ZoneInfo("Africa/Nairobi")
CLOSES = datetime(2027, 1, 20, 11, 0, tzinfo=NAIROBI)
TITLE = (
    "Supply, Installation and Commissioning of an Integrated Revenue Management System"
)


def ppip(**changes: Any) -> TenderStub:
    stub = TenderStub(
        portal="PPIP",
        portal_key="ocds-example-000001",
        title=TITLE,
        tender_ref="KXA/ICT/001/2026-2027",
        pe_name="Example County Government",
        pe_portal_id=9001,
        category_id=4,
        category="Consultancy Services",
        method="Open Tender",
        published_at=datetime(2026, 12, 20, 9, 0, tzinfo=NAIROBI),
        close_at=CLOSES,
        terminated=False,
        documents=(),
        raw={"ocid": "ocds-example-000001"},
    )
    return replace(stub, **changes)


def egp(**changes: Any) -> TenderStub:
    stub = TenderStub(
        portal="EGP",
        portal_key="70001",
        title=TITLE.upper(),
        tender_ref="KXA-ICT-001-2026/2027",
        pe_name="EXAMPLE  COUNTY GOVERNMENT",
        pe_portal_id=None,
        category_id=3,
        category="Consultancy Services",
        method=None,
        published_at=None,
        close_at=CLOSES,
        terminated=False,
        documents=(),
        raw={"tenderId": 70001},
    )
    return replace(stub, **changes)


def sources(tender_id: int) -> set[str]:
    return set(
        TenderSource.objects.filter(tender_id=tender_id).values_list(
            "portal", flat=True
        )
    )


# --- the listed tests -------------------------------------------------------------------------


def test_same_normalised_reference_and_entity_is_one_tender() -> None:
    first, created_first = store_tender(ppip())
    second, created_second = store_tender(
        egp(title="Consultancy for a revenue system", close_at=None)
    )
    assert created_first and not created_second
    assert first == second
    assert Tender.objects.count() == 1
    assert sources(first) == {"PPIP", "EGP"}


def test_different_reference_but_similar_title_and_same_closing_date_is_one_tender() -> (
    None
):
    first, _ = store_tender(ppip())
    title = TITLE.replace("an Integrated", "Integrated") + "."
    assert dedup.title_similarity(TITLE, title) >= dedup.TITLE_SIMILARITY
    second, created = store_tender(
        egp(
            tender_ref="EXAMPLE/CG/T/17/2026",
            title=title,
            close_at=CLOSES.replace(hour=10),  # the same day, another hour
        )
    )
    assert not created
    assert first == second
    assert sources(first) == {"PPIP", "EGP"}


def test_similar_titles_from_different_entities_stay_separate() -> None:
    first, _ = store_tender(ppip())
    second, created = store_tender(egp(pe_name="Another County Government"))
    assert created
    assert first != second
    assert Tender.objects.count() == 2
    assert sources(first) == {"PPIP"} and sources(second) == {"EGP"}


# --- the rest of §6.2.4 -----------------------------------------------------------------------


def test_the_reference_is_normalised_as_the_blueprint_says() -> None:
    assert dedup.normalise_ref(" kxa/ict-001 (2026_27) ") == "KXAICT001202627"
    assert dedup.normalise_ref(None) == ""
    tender_id, _ = store_tender(ppip())
    assert Tender.objects.get(pk=tender_id).tender_ref_normalised == (
        "KXAICT00120262027"
    )


def test_same_reference_from_another_entity_stays_separate() -> None:
    first, _ = store_tender(ppip())
    second, created = store_tender(
        egp(pe_name="Another County Government", title="Something else entirely")
    )
    assert created and first != second


def test_similar_title_with_another_closing_date_stays_separate() -> None:
    store_tender(ppip())
    _, created = store_tender(
        egp(tender_ref="OTHER/1", close_at=CLOSES.replace(day=27))
    )
    assert created


def test_similar_title_without_a_closing_date_stays_separate() -> None:
    store_tender(ppip())
    _, created = store_tender(egp(tender_ref="OTHER/1", close_at=None))
    assert created


def test_title_below_the_threshold_stays_separate() -> None:
    store_tender(ppip())
    title = "Supply and Installation of a Revenue System"
    assert dedup.title_similarity(TITLE, title) < dedup.TITLE_SIMILARITY
    _, created = store_tender(egp(tender_ref="OTHER/1", title=title))
    assert created


def test_the_closing_date_is_compared_in_nairobi_time() -> None:
    store_tender(ppip(close_at=datetime(2027, 1, 20, 0, 30, tzinfo=NAIROBI)))
    # 23:30 UTC on the 19th is 02:30 on the 20th in Nairobi.
    utc_evening = datetime(2027, 1, 19, 23, 30, tzinfo=ZoneInfo("UTC"))
    _, created = store_tender(egp(tender_ref="OTHER/1", close_at=utc_evening))
    assert not created


def test_two_tenders_on_the_same_portal_are_never_merged() -> None:
    first, _ = store_tender(ppip())
    second, created = store_tender(ppip(portal_key="ocds-example-000002"))
    assert created and first != second


def test_a_tender_already_seen_on_both_portals_takes_no_third_row() -> None:
    first, _ = store_tender(ppip())
    store_tender(egp())
    second, created = store_tender(egp(portal_key="70002"))
    assert created and second != first
    assert sources(first) == {"PPIP", "EGP"}


def test_seen_again_the_merged_tender_keeps_both_rows() -> None:
    first, _ = store_tender(ppip())
    store_tender(egp())
    again, created = store_tender(egp())
    assert not created and again == first
    again, created = store_tender(ppip())
    assert not created and again == first
    assert TenderSource.objects.count() == 2


def test_the_reference_match_wins_over_a_title_match() -> None:
    by_title, _ = store_tender(ppip(tender_ref="OTHER/1"))
    by_ref, _ = store_tender(
        ppip(portal_key="ocds-example-000002", title="Audit services")
    )
    merged, _ = store_tender(egp())
    assert merged == by_ref != by_title


def test_two_tenders_with_the_reference_are_not_guessed_between() -> None:
    store_tender(ppip(title="Lot 1: audit"))
    store_tender(ppip(portal_key="ocds-example-000002", title="Lot 2: payroll"))
    _, created = store_tender(egp(title="Unrelated", close_at=None))
    assert created


def test_the_best_title_is_chosen_and_a_tie_is_not_guessed() -> None:
    close, _ = store_tender(ppip(tender_ref=None, title=TITLE + " Phase II"))
    exact, _ = store_tender(ppip(portal_key="ocds-example-000002", tender_ref=None))
    merged, _ = store_tender(egp(tender_ref=None))
    assert merged == exact != close
    store_tender(ppip(portal_key="ocds-example-000003", tender_ref=None, title="A b"))
    store_tender(ppip(portal_key="ocds-example-000004", tender_ref=None, title="A b"))
    _, created = store_tender(egp(portal_key="70002", tender_ref=None, title="a b"))
    assert created


def test_the_first_portals_values_stay_and_the_second_fills_gaps() -> None:
    tender_id, _ = store_tender(ppip(method=None))
    store_tender(
        egp(
            title="Consultancy for a revenue system",
            method="Request for Proposal",
            close_at=CLOSES.replace(hour=15),
            registration_call=True,
        )
    )
    tender = Tender.objects.get(pk=tender_id)
    assert tender.title == TITLE
    assert tender.tender_ref == "KXA/ICT/001/2026-2027"
    assert tender.closing_at == CLOSES
    assert tender.method == "Request for Proposal"
    assert tender.is_registration_call
    store_tender(ppip(title="Corrected title"))
    assert Tender.objects.get(pk=tender_id).title == "Corrected title"


def test_a_cancellation_on_either_portal_cancels_the_tender() -> None:
    tender_id, _ = store_tender(ppip())
    store_tender(egp(terminated=True))
    assert Tender.objects.get(pk=tender_id).status == "CANCELLED"


def test_the_merge_is_in_the_audit_log() -> None:
    tender_id, _ = store_tender(ppip())
    store_tender(egp(tender_ref="OTHER/1"))
    rows = AuditLog.objects.filter(entity="tender", entity_id=str(tender_id))
    details = [row.details for row in rows.order_by("pk")]
    assert "merged" not in details[0]
    assert details[1]["merged"] == {"with": "PPIP", "by": "title"}
    assert details[1]["portal"] == "EGP" and details[1]["new"] is False


def test_title_similarity_ignores_case_spacing_and_punctuation() -> None:
    assert (
        dedup.title_similarity("Supply of  ICT-Equipment.", "SUPPLY OF ICT EQUIPMENT")
        == 1
    )
    assert dedup.title_similarity("", "anything") == 0
