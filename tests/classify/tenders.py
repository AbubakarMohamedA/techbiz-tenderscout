"""Recorded tenders for the classifier's tests."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import Any

from django.utils import timezone

from tenderscout.db.models import Tender
from tenderscout.portals.ppip.parse import parse_active_page
from tenderscout.portals.records import store_tender
from tenderscout.portals.types import TenderStub
from tests.portals.ppip_data import page_of, tender


def ppip_stub(title: str, number: int = 1, **changes: Any) -> TenderStub:
    record = tender() | {"id": number, "ocid": f"ocds-{number}", "title": title}
    record["tender_ref"] = f"X/{number}/2026"
    record["description"] = changes.pop("description", None)
    stub = parse_active_page(page_of([record])).stubs[0]
    closing = timezone.now() + timedelta(days=10)
    values: dict[str, Any] = {"close_at": closing}
    return replace(stub, **(values | changes))


def recorded(title: str, number: int = 1, **changes: Any) -> Tender:
    """The row of a tender listed on PPIP under this title."""
    tender_id, _ = store_tender(ppip_stub(title, number, **changes))
    return Tender.objects.get(pk=tender_id)


def egp_stub(title: str, number: int = 1, **changes: Any) -> TenderStub:
    """A tender as e-GP's list shows it: the title only."""
    values: dict[str, Any] = {
        "portal": "EGP",
        "portal_key": str(number),
        "documents": (),
        "raw": {"list": {"tenderdetailid": number, "tendertitle": title}},
        "pe_portal_id": None,
    }
    return replace(ppip_stub(title, number), **(values | changes))


def with_brief(stub: TenderStub, brief: str) -> TenderStub:
    """The listed e-GP tender, after its notice was read."""
    notice = {"tenderTitle": stub.title, "reqBrief": brief}
    return replace(stub, raw={**stub.raw, "notice": notice}, description=brief)
