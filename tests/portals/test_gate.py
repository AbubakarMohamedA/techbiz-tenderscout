"""The category gate (§9.0) on listed tenders. The Goods examples are made up: no real Goods tender
for software has been found yet (portal-samples/category-check/RESULTS.md)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest
from asgiref.sync import async_to_sync
from django.conf import settings

from tenderscout.db.models import AuditLog, Tender, TenderSource
from tenderscout.portals.base import PortalStop
from tenderscout.portals.egp.parse import parse_categories, parse_list
from tenderscout.portals.gate import (
    Category,
    CategoryGate,
    Judgement,
    ReadNotice,
    Rules,
    Verdict,
    category_of,
)
from tenderscout.portals.ppip.parse import parse_active_page
from tenderscout.portals.records import store_tender
from tenderscout.portals.types import TenderStub
from tests.portals import egp_site, ppip_data

pytestmark = pytest.mark.fr("FR-013")

# Each portal's own numbers: 3 and 4 mean the opposite on the other one.
IDS = {
    "EGP": {"GOODS": 1, "WORKS": 2, "CONSULTANCY": 3, "NON_CONSULTANCY": 4},
    "PPIP": {"GOODS": 1, "WORKS": 2, "NON_CONSULTANCY": 3, "CONSULTANCY": 4},
}


def listed(
    title: str, kind: str | None, portal: str = "PPIP", **changes: Any
) -> TenderStub:
    (stub,) = parse_active_page(ppip_data.page_of([ppip_data.tender()])).stubs
    category_id = IDS[portal][kind] if kind else None
    changes = {"category": kind, "category_id": category_id} | changes
    return replace(stub, portal=portal, title=title, **changes)


def judge(stub: TenderStub) -> Judgement:
    return Rules(settings.TENDERSCOUT_CONFIG.keywords).judge(stub)


def gate(run_id: int = 7, include: str | None = None) -> CategoryGate:
    keywords = settings.TENDERSCOUT_CONFIG.keywords
    if include:
        keywords = keywords.model_copy(update={"include": [*keywords.include, include]})
    return CategoryGate(keywords, run_id)


def admit(
    gate: CategoryGate, stub: TenderStub, read_notice: ReadNotice | None = None
) -> TenderStub | None:
    return async_to_sync(gate.admit)(stub, read_notice)


def drops() -> list[AuditLog]:
    return list(AuditLog.objects.filter(action="DECISION").order_by("id"))


# --- the category, by ID ------------------------------------------------------------------------
@pytest.mark.parametrize("portal", ["EGP", "PPIP"])
@pytest.mark.parametrize("category", list(Category))
def test_the_category_comes_from_the_portals_own_id(
    portal: str, category: Category
) -> None:
    stub = listed("Anything", category.value, portal, category="Renamed by the portal")
    assert category_of(stub) is category


def test_ids_3_and_4_are_swapped_between_the_portals() -> None:
    as_listed = {"category": "Goods", "category_id": 3}  # the text is not used
    ppip = listed("Anything", None, "PPIP", **as_listed)
    egp = listed("Anything", None, "EGP", **as_listed)
    assert category_of(ppip) is Category.NON_CONSULTANCY
    assert category_of(egp) is Category.CONSULTANCY


def test_recorded_ppip_tenders_are_matched_by_the_id_in_their_json() -> None:
    record = ppip_data.tender()
    assert record["procurement_category"]["id"] == 4
    record["procurement_category"]["title"] = "Works"
    (stub,) = parse_active_page(ppip_data.page_of([record])).stubs
    assert category_of(stub) is Category.CONSULTANCY
    assert judge(stub).verdict is Verdict.KEEP


def test_recorded_egp_rows_get_their_id_from_the_portals_lookup() -> None:
    ids = parse_categories(egp_site.load("procurement-types.json"))
    page = parse_list(egp_site.load("active-page-1.json"), ids)
    found = {s.category: (s.category_id, category_of(s)) for s in page.stubs}
    assert found == {
        "Works": (2, Category.WORKS),
        "Goods": (1, Category.GOODS),
        "Non Consultancy Services": (4, Category.NON_CONSULTANCY),
    }
    assert page.drift == ()


def test_a_category_renamed_in_egps_lookup_and_list_keeps_its_id() -> None:
    types = egp_site.load("procurement-types.json")
    types[3]["procurementType"] = "Works and Other Services"
    body = egp_site.load("active-page-1.json")
    body["respData"]["tenderDetails"][2]["procurementCategory"] = (
        "WORKS AND  OTHER SERVICES"
    )
    stub = parse_list(body, parse_categories(types)).stubs[2]
    assert (stub.category_id, category_of(stub)) == (4, Category.NON_CONSULTANCY)


def test_a_category_missing_from_egps_lookup_is_reported_and_the_tender_kept() -> None:
    ids = parse_categories(egp_site.load("procurement-types.json"))
    body = egp_site.load("active-page-1.json")
    rows = body["respData"]["tenderDetails"]
    rows[1]["procurementCategory"] = "Disposal"
    rows[2]["procurementCategory"] = None
    page = parse_list(body, ids)
    assert len(page.stubs) == 10
    assert page.drift == (
        "tenderDetails[1].procurementCategory: not in the portal's lookup",
    )
    assert [s.category_id for s in page.stubs[1:3]] == [None, None]


@pytest.mark.parametrize(
    "body", [None, {}, [], [{"id": 1, "procurementType": "Goods"}]]
)
def test_an_unknown_lookup_shape_is_a_stop_condition(body: object) -> None:
    with pytest.raises(PortalStop, match="get-master-procurementtype"):
        parse_categories(body)


# --- what is kept -------------------------------------------------------------------------------
@pytest.mark.parametrize("category", ["CONSULTANCY", "NON_CONSULTANCY"])
def test_services_always_go_on_to_classification(category: str) -> None:
    assert judge(listed("Cleaning services", category)).verdict is Verdict.KEEP


@pytest.mark.parametrize(
    "title",
    [
        "Supply, delivery and installation of asset management software",
        "SUPPLY OF AN ERP AND RELATED FURNITURE",  # excluded words do not hide it
        "Supply and implementation of an e-procurement platform",
        "Supply of an E – Procurement portal",
    ],
)
def test_goods_that_look_like_software_are_kept(title: str) -> None:
    assert judge(listed(title, "GOODS")).verdict is Verdict.KEEP


@pytest.mark.parametrize(
    "title",
    [
        "Procurement of office stationery and related supplies",
        "PROPOSED SUPPLY AND DELIVERY OF FURNITURE",
        "Supply and installation of a water supply system",  # "system" is part of it
        "Supply of motor  vehicle spare parts and fuel",
    ],
)
def test_goods_that_are_clearly_not_software_are_dropped(title: str) -> None:
    judged = judge(listed(title, "GOODS"))
    assert judged.verdict is Verdict.DROP
    assert "Goods" in judged.reason


@pytest.mark.parametrize(
    "title",
    [
        "BARINGO NORTH PIPES",
        "Supply of laptops and tablets",
        "Supply of 57 broadcasters",  # no word of the list inside another word
    ],
)
def test_goods_with_no_sign_either_way_are_unclear(title: str) -> None:
    assert judge(listed(title, "GOODS")).verdict is Verdict.UNCLEAR


def test_the_item_description_counts_as_well_as_the_title() -> None:
    record = ppip_data.tender()
    record["procurement_category"].update(id=1, title="Goods")
    record.update(title="Furniture", description="Furniture and a billing system")
    (stub,) = parse_active_page(ppip_data.page_of([record])).stubs
    assert judge(stub).verdict is Verdict.KEEP


def test_a_tender_of_an_unknown_category_is_judged_like_goods() -> None:
    assert judge(listed("Revenue system", None)).verdict is Verdict.KEEP
    assert judge(listed("Pipes", None)).verdict is Verdict.UNCLEAR
    assert judge(listed("Furniture", None)).verdict is Verdict.DROP
    new_one = listed("Pipes", None, category="Leasing", category_id=9)
    assert judge(new_one).verdict is Verdict.UNCLEAR


def test_works_are_dropped_whatever_the_title_says() -> None:
    stub = listed("Construction of a digital hub and its software", "WORKS")
    judged = judge(stub)
    assert (judged.verdict, judged.registration_call) == (Verdict.DROP, False)
    assert "Works" in judged.reason


# --- registration calls (§9.5) ------------------------------------------------------------------
@pytest.mark.parametrize("category", [*Category, None])
@pytest.mark.parametrize(
    "title",
    [
        "REGISTRATION OF SUPPLIERS FOR FURNITURE, FY 2026-2028",
        "Pre - qualification of contractors",
        "PRE–QUALIFICATION OF FIRMS",
        "Prequalification for supply of stationery",
        "Supplier\nregistration for the financial year 2027",
    ],
)
def test_a_registration_call_is_kept_in_every_category(
    title: str, category: Category | None
) -> None:
    judged = judge(listed(title, category.value if category else None))
    assert (judged.verdict, judged.registration_call) == (Verdict.KEEP, True)


def test_a_registration_call_is_also_found_in_the_description() -> None:
    stub = listed("Furniture", "GOODS", description="Registration of suppliers")
    assert judge(stub).registration_call


def test_a_word_that_only_looks_like_registration_is_not_a_call() -> None:
    stub = listed("Road works by prequalified contractors", "WORKS")
    assert judge(stub).verdict is Verdict.DROP


@pytest.mark.django_db
def test_a_recorded_registration_call_is_marked_on_the_tender() -> None:
    call = admit(gate(), listed("Registration of suppliers of furniture", "GOODS"))
    assert call is not None
    tender_id, _ = store_tender(call)
    assert Tender.objects.get(pk=tender_id).is_registration_call is True

    store_tender(replace(call, title="Suppliers", registration_call=False))
    assert Tender.objects.get(pk=tender_id).is_registration_call is True


# --- the log ------------------------------------------------------------------------------------
@pytest.mark.django_db
def test_every_dropped_tender_is_logged_with_its_category_and_reason() -> None:
    works = listed("Construction of a wall", "WORKS", portal_key="a", category="Works")
    goods = listed("Furniture", "GOODS", portal_key="b", category="Goods")

    assert [admit(gate(), s) for s in (works, goods)] == [None, None]

    rows = drops()
    assert [(r.actor, r.entity, r.entity_id) for r in rows] == [
        ("SYSTEM", "listed_tender", "PPIP:a"),
        ("SYSTEM", "listed_tender", "PPIP:b"),
    ]
    first, second = (r.details for r in rows)
    assert first["decision"] == second["decision"] == "DROPPED"
    assert (first["category"], first["category_id"]) == ("Works", 2)
    assert (second["category"], second["category_id"]) == ("Goods", 1)
    assert first["reason"] == "Works"
    assert "furniture" in second["reason"]
    assert (first["title"], first["run_id"]) == ("Construction of a wall", 7)


@pytest.mark.django_db
def test_a_kept_tender_is_not_logged_as_dropped() -> None:
    stub = listed("Pipes", "GOODS")
    assert admit(gate(), stub) == stub
    assert drops() == []


@pytest.mark.django_db
def test_the_same_drop_is_logged_once_and_a_new_one_again() -> None:
    stub = listed("Furniture", "GOODS")
    admit(gate(1), stub)
    admit(gate(2), stub)  # the next night
    assert len(drops()) == 1

    admit(
        gate(3), replace(stub, title="Furniture, stationery")
    )  # the portal changed it
    admit(gate(4, include="chairs"), stub)  # we changed the keywords
    assert [r.details["run_id"] for r in drops()] == [1, 3, 4]


# --- the notice of an unclear one ---------------------------------------------------------------
class Notices:
    """Stands in for the adapter opening a notice."""

    def __init__(self, description: str) -> None:
        self.description = description
        self.opened = 0

    async def __call__(self, stub: TenderStub) -> TenderStub:
        self.opened += 1
        return replace(stub, description=self.description)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("description", "kept"),
    [
        ("Pipes, with a billing system", True),
        ("Pipes", True),  # still unclear
        ("Pipes for plumbing", False),
    ],
)
def test_the_notice_decides_about_an_unclear_one(description: str, kept: bool) -> None:
    read = Notices(description)
    admitted = admit(gate(), listed("Pipes", "GOODS", "EGP"), read)
    assert read.opened == 1
    assert (admitted is not None) is kept
    assert len(drops()) == (0 if kept else 1)
    if admitted:
        assert admitted.description == description


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("title", "category"),
    [("Furniture", "GOODS"), ("Software", "GOODS"), ("Pipes", "WORKS")],
)
def test_no_notice_is_opened_when_the_list_is_clear(title: str, category: str) -> None:
    read = Notices("anything")
    admit(gate(), listed(title, category, "EGP"), read)
    assert read.opened == 0


@pytest.mark.django_db
def test_a_notice_that_led_to_a_drop_is_not_opened_again_until_something_changes() -> (
    None
):
    read = Notices("Pipes for plumbing")
    stub = listed("Pipes", "GOODS", "EGP")
    assert admit(gate(), stub, read) is None
    assert admit(gate(), stub, read) is None
    assert (read.opened, len(drops())) == (1, 1)

    read.description = "A system"
    assert admit(gate(), replace(stub, title="Pipes and more"), read) is not None
    assert read.opened == 2


# --- tenders the bot already has ----------------------------------------------------------------
@pytest.mark.django_db
def test_a_tender_already_recorded_stays_and_its_notice_is_not_opened() -> None:
    """Also one a person supplied: its dates must be kept up to date."""
    stub = listed("Pipes", "GOODS", "EGP", portal_key="41495")
    store_tender(stub)
    read = Notices("Pipes for plumbing")
    assert admit(gate(), stub, read) == stub
    assert admit(gate(), replace(stub, category_id=2), read) is not None  # now Works
    assert read.opened == 0
    assert drops() == []


@pytest.mark.django_db
def test_a_works_tender_supplied_by_hand_without_its_id_is_kept() -> None:
    stub = listed(
        "Wall", "WORKS", "EGP", portal_key="41495", tender_ref="NIRA/913/0463/2026-27"
    )
    tender = Tender.objects.create(title="Wall", tender_ref=stub.tender_ref)
    TenderSource.objects.create(
        tender=tender, portal="EGP", portal_key="ref:NIRA9130463202627"
    )
    assert admit(gate(), stub) == stub


@pytest.mark.django_db
def test_reading_the_list_again_does_not_erase_what_the_notice_said() -> None:
    seen = listed("Pipes", "GOODS", "EGP", raw={"list": {"n": 1}, "notice": {"x": 1}})
    tender_id, _ = store_tender(seen)
    assert seen.published_at is not None

    listed_again = replace(
        seen, raw={"list": {"n": 2}}, published_at=None, close_at=None
    )
    store_tender(listed_again)

    tender = Tender.objects.get(pk=tender_id)
    assert tender.published_at == seen.published_at
    assert tender.closing_at == seen.close_at
    source = TenderSource.objects.get()
    assert source.raw_json == {"list": {"n": 2}, "notice": {"x": 1}}
