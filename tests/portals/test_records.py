"""A listed tender's row (§6.2.2 step 3): found again by its portal key, with its entity."""

from __future__ import annotations

from dataclasses import replace

import pytest

from tenderscout.db.models import ProcuringEntity, Tender, TenderSource
from tenderscout.portals.ppip.parse import parse_active_page
from tenderscout.portals.records import store_tender
from tenderscout.portals.types import TenderStub
from tests.portals.ppip_data import SYSTEM, load

pytestmark = [pytest.mark.fr("FR-009"), pytest.mark.django_db]


def _stub(index: int = 0) -> TenderStub:
    return parse_active_page(load(SYSTEM)).stubs[index]


def test_an_entity_known_by_name_gets_ppips_id() -> None:
    known = ProcuringEntity.objects.create(
        name="Office of the Registrar of Political Parties",
        name_normalised="OFFICE OF THE REGISTRAR OF POLITICAL PARTIES",
    )
    store_tender(
        replace(_stub(), pe_name="  Office of the  Registrar of Political Parties")
    )
    known.refresh_from_db()
    assert known.ppip_pe_id == 5254
    assert ProcuringEntity.objects.count() == 1


def test_an_entity_is_found_by_ppips_id_whatever_its_name() -> None:
    known = ProcuringEntity.objects.create(
        name="ORPP", name_normalised="ORPP", ppip_pe_id=5254
    )
    tender_id, created = store_tender(_stub())
    assert created
    assert Tender.objects.get(pk=tender_id).pe == known


def test_an_entity_with_no_ppip_id_is_matched_by_name() -> None:
    first, _ = store_tender(replace(_stub(), pe_portal_id=None))
    second, _ = store_tender(
        replace(_stub(1), pe_portal_id=None, pe_name=_stub().pe_name)
    )
    assert Tender.objects.get(pk=first).pe == Tender.objects.get(pk=second).pe
    assert ProcuringEntity.objects.get().ppip_pe_id is None


def test_a_source_row_without_its_tender_is_refused() -> None:
    stub = _stub()
    TenderSource.objects.create(portal="PPIP", portal_key=stub.portal_key)
    with pytest.raises(ValueError, match="has no tender"):
        store_tender(stub)
