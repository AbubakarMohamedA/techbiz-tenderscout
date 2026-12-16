"""Version 1 from the 21 analysed tenders: counts, methods, levels and our status (§15.5)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from django.utils import timezone

from tenderscout.catalogue import latest, load_sample, set_lead_time
from tenderscout.catalogue.definitions import definitions
from tenderscout.catalogue.show import Catalogue, Entry, frequency_text
from tenderscout.db.models import (
    AuditLog,
    CatalogueVersion,
    ComplianceItem,
    StaffProfile,
    Tender,
)

pytestmark = [pytest.mark.fr("FR-024"), pytest.mark.django_db]


def newest() -> Catalogue:
    catalogue = latest()
    assert catalogue is not None
    return catalogue


def entry(key: str, **filters: Any) -> Entry:
    found = [e for e in newest().entries(**filters) if e.key == key]
    assert len(found) == 1, [e.key for e in newest().entries(**filters)]
    return found[0]


# Version 1 --------------------------------------------------------------------------------


def test_version_1_is_the_sample_of_21_tenders_and_needs_no_census() -> None:
    assert not Tender.objects.exists()  # no census, nothing learned
    load_sample()
    assert newest().version == 1
    assert newest().label == "sample of 21 tenders"
    assert len(newest().entries()) == 51
    tax = entry("TAX_COMPLIANCE")
    assert tax.frequency == "21 of 21"
    assert tax.issuing_body == "Kenya Revenue Authority (iTax)"
    assert 2 <= len(tax.citations) <= 3
    assert "KE-ICTA-571739-NC-RFP" in tax.citations[0]
    assert "p. " in tax.citations[0]


def test_every_list_says_that_no_person_checked_the_21_analyses() -> None:
    load_sample()
    text = newest().as_text(method="RFQ")
    assert "sample of 21 tenders" in text
    assert "No person has checked the analyses of the 21 sample tenders" in text
    assert "not how often it happens nationally" in text


def test_loading_again_changes_nothing() -> None:
    load_sample()
    load_sample()
    assert CatalogueVersion.objects.count() == 1


def test_priority_is_high_for_knockouts_and_from_30_percent() -> None:
    load_sample()
    assert entry("KENYAN_CITIZEN_OWNED").priority == "HIGH"  # 1 of 21, but pass/fail
    assert entry("INSURANCE_THIRD_PARTY").priority == "HIGH"  # 9 of 21
    assert entry("WIBA_EMPLOYER_LIABILITY_INSURANCE").priority == "NORMAL"  # 4 of 21


def test_the_sample_file_agrees_with_itself() -> None:
    sample = definitions()
    assert len(sample.tenders) == 21
    assert not any(t.checked for t in sample.tenders.values())
    for item in sample.items:
        assert set(item.tenders) <= set(sample.tenders), item.key
        assert {c.tender for c in item.citations} <= set(item.tenders), item.key


# Counts, methods and levels ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("count", "of", "text"),
    [
        (7, 30, "7 of 30"),
        (49, 49, "49 of 49"),
        (25, 50, "50% (25 of 50)"),
        (41, 112, "37% (41 of 112)"),
        (1, 400, "under 1% (1 of 400)"),
        (0, 0, "0 of 0"),
    ],
)
def test_counts_until_50_tenders_then_percent(count: int, of: int, text: str) -> None:
    assert frequency_text(count, of) == text


def test_items_are_split_by_method() -> None:
    load_sample()
    assert entry("CR12", method="OPEN").frequency == "10 of 12"
    assert entry("CR12", method="RFP").frequency == "2 of 3"
    rfq = {e.key for e in newest().entries(method="RFQ")}
    assert "TAX_COMPLIANCE" in rfq
    assert "CR12" not in rfq  # the one RFQ does not ask for it
    with pytest.raises(ValueError, match="RFB"):
        newest().entries(method="RFB")


def test_items_are_split_by_firm_and_staff_level() -> None:
    load_sample()
    staff = {e.key for e in newest().entries(level="INDIVIDUAL")}
    firm = {e.key for e in newest().entries(level="FIRM")}
    assert "KEY_STAFF_PROJECT_MANAGER" in staff
    assert "TAX_COMPLIANCE" in firm
    assert not staff & firm
    assert len(staff) + len(firm) == 51


# Our status -------------------------------------------------------------------------------


def test_register_rows_are_created_as_unknown_with_an_audit_row() -> None:
    ComplianceItem.objects.create(key="CR12", held=False)
    load_sample()
    assert ComplianceItem.objects.get(pk="CR12").held is False
    assert ComplianceItem.objects.get(pk="OEM_PARTNER_TIERS").held is None
    created = AuditLog.objects.filter(entity="compliance_item")
    assert created.filter(entity_id="OEM_PARTNER_TIERS").count() == 1
    assert not created.filter(entity_id="CR12").exists()


@pytest.mark.parametrize(
    ("values", "days_left", "status"),
    [
        ({}, None, "UNKNOWN"),
        ({"held": False}, None, "MISSING"),
        ({"held": True}, None, "HELD"),
        ({"held": True}, 31, "HELD"),
        ({"held": True}, 30, "EXPIRING"),
        ({"held": True}, 0, "EXPIRING"),
        ({"held": True}, -1, "MISSING"),
        ({"number_value": 3}, None, "HELD"),
        ({"number_value": 0}, None, "MISSING"),
    ],
)
def test_status_comes_from_the_register(
    values: dict[str, Any], days_left: int | None, status: str
) -> None:
    load_sample()
    if days_left is not None:
        until = timezone.localdate() + timedelta(days=days_left)
        values = values | {"valid_until": until}
    ComplianceItem.objects.filter(pk="TAX_COMPLIANCE").update(
        **({"held": None} | values)
    )
    assert entry("TAX_COMPLIANCE").status == status


def test_figures_of_the_register_are_not_shown() -> None:
    load_sample()
    ComplianceItem.objects.filter(pk="TURNOVER_AVG_3Y").update(number_value=45_678_901)
    assert entry("TURNOVER_AVG_3Y").status == "HELD"
    assert "45678901" not in newest().as_text().replace(",", "")


def test_status_of_staff_items_comes_from_the_role_profiles() -> None:
    load_sample()
    key = "KEY_STAFF_PROJECT_MANAGER"
    assert entry(key).status == "UNKNOWN"  # no profiles yet
    profile = StaffProfile.objects.create(
        code="PM-1", role="Project Manager", certifications={"PMP": False}
    )
    assert entry(key).status == "MISSING"
    profile.certifications = {"pmp": True}
    profile.save()
    assert entry(key).status == "HELD"
    assert entry("KEY_STAFF_QA").status == "MISSING"
    assert entry("KEY_STAFF_CVS").status == "UNKNOWN"  # CVs are never in the bot
    StaffProfile.objects.update(active=False)
    assert entry(key).status == "UNKNOWN"


def test_forms_signed_for_each_bid_have_no_held_status() -> None:
    load_sample()
    assert entry("SELF_DECLARATION_NOT_DEBARRED").status == "PER_BID"
    assert entry("SIMILAR_PROJECTS_COMPLETED").status == "UNKNOWN"


# Lead times -------------------------------------------------------------------------------


def test_a_lead_time_is_set_by_a_role_and_audited() -> None:
    load_sample()
    set_lead_time("ICTA_ACCREDITATION", "6 weeks", by="COMPLIANCE_OFFICER")
    assert entry("ICTA_ACCREDITATION").lead_time == "6 weeks"
    row = AuditLog.objects.get(entity="catalogue_item")
    assert (row.actor, row.entity_id) == ("COMPLIANCE_OFFICER", "ICTA_ACCREDITATION")
    assert row.details["changes"]["lead_time"]["new"] == "6 weeks"
    for key, text, by in [("NO_SUCH", "x", "y"), ("CR12", " ", "y"), ("CR12", "x", "")]:
        with pytest.raises(ValueError, match=r"NO_SUCH|lead time|role"):
            set_lead_time(key, text, by=by)
