"""Learned tenders refresh the catalogue; people's answers stay (§15.5)."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from django.utils import timezone

from tenderscout.catalogue import load_sample, refresh, set_lead_time
from tenderscout.db.models import (
    CatalogueItem,
    CatalogueVersion,
    ComplianceItem,
    Notification,
)
from tests.catalogue.tenders import learned
from tests.catalogue.test_catalogue import entry, newest

pytestmark = [pytest.mark.fr("FR-024"), pytest.mark.django_db]

TAX = "Valid tax compliance certificate"
LICENCE = {"text": "Practising licence", "requirement_type": "PROFESSIONAL_BODY"}


def test_two_wordings_merge_into_one_item_counted_once_per_tender() -> None:
    learned(TAX, "Current certificate of tax compliance", method_code="RFQ")
    learned("Current certificate of tax compliance", method_code="RFQ")
    refresh()
    assert entry("TAX_COMPLIANCE").frequency == "23 of 23"
    assert entry("TAX_COMPLIANCE", method="RFQ").frequency == "3 of 3"
    tax_items = CatalogueItem.objects.filter(version=2, key__contains="TAX")
    assert [i.key for i in tax_items] == ["TAX_COMPLIANCE"]


def test_learned_tenders_refresh_the_counts_without_losing_answers() -> None:
    load_sample()
    answer = {"held": True, "valid_until": date(2099, 6, 30), "updated_by": "owner"}
    rows = ComplianceItem.objects.filter(pk="TAX_COMPLIANCE")
    rows.update(**answer)
    set_lead_time("ICTA_ACCREDITATION", "About 6 weeks", by="COMPLIANCE_OFFICER")

    learned(TAX)
    refresh()

    assert newest().version == 2
    assert newest().label == "22 tenders: 1 learned by the bot, 21 of the first sample"
    assert entry("TAX_COMPLIANCE").frequency == "22 of 22"
    assert entry("CR12").frequency == "16 of 22"
    assert rows.values(*answer).get() == answer
    assert entry("TAX_COMPLIANCE").status == "HELD"
    assert entry("ICTA_ACCREDITATION").lead_time == "About 6 weeks"
    assert CatalogueItem.objects.filter(version=1).count() == 51  # version 1 is kept


def test_the_catalogue_changes_to_percent_at_50_tenders() -> None:
    for _ in range(28):
        learned(TAX)
    refresh()
    assert entry("TAX_COMPLIANCE").frequency == "49 of 49"
    learned("CR12 issued within 6 months")
    refresh()
    assert entry("TAX_COMPLIANCE").frequency == "98% (49 of 50)"


def test_without_learned_tenders_a_refresh_keeps_version_1() -> None:
    refresh()
    refresh()
    assert list(CatalogueVersion.objects.values_list("pk", flat=True)) == [1]


def test_only_completely_learned_software_tenders_count() -> None:
    learned(TAX, status="EXTRACTED")
    learned(TAX, status="EXCLUDED")
    learned(TAX, status=None, is_software=False)
    learned()  # no requirement was read
    refresh()
    assert newest().version == 1
    learned(TAX, status=None)  # the nightly run, after go-live
    refresh()
    assert entry("TAX_COMPLIANCE").frequency == "22 of 22"


def test_a_sample_tender_that_the_bot_learned_is_not_counted_twice() -> None:
    learned(TAX, tender_ref="ORPP/OT/02/2026-2027", method_code="RFP")
    by_id = learned(TAX, method_code="RFQ")
    by_id.tendersource_set.create(portal="EGP", portal_key="39296")
    refresh()
    assert entry("TAX_COMPLIANCE").frequency == "21 of 21"
    assert entry("TAX_COMPLIANCE", method="RFP").frequency == "3 of 3"
    label = "21 tenders: 2 learned by the bot, 19 of the first sample"
    assert newest().label == label


def test_learned_tenders_add_thresholds_citations_and_who_checked() -> None:
    within = {"text": "CR12 within 6 months", "normalised": {"within_months": 6}}
    first = learned(within, tender_ref="A/1", checked=True)
    learned(within, tender_ref="A/2")
    learned({"text": "Recent CR12", "normalised": {"within_months": 3}})
    refresh()
    threshold = entry("CR12").threshold
    assert "within months: 6 (2 of 3), 3 (1 of 3)" in threshold
    assert "6 months of closing" in threshold  # what the sample said stays
    assert len(entry("CR12").citations) == 3
    assert "A/1, Tender document, p. 1" in entry("CR12").citations
    stored = CatalogueItem.objects.get(version=2, key="CR12").citations
    assert first.requirement_set.get().pk in [c["requirement_id"] for c in stored]
    assert "A person has checked 1 of the 3 learned tenders." in newest().notes


def test_citations_that_were_not_found_on_their_page_are_no_examples() -> None:
    tender = learned(TAX, tender_ref="B/1")
    tender.requirement_set.get().sourcecitation_set.update(match="NOT_FOUND")
    refresh()
    assert not any("B/1" in c for c in entry("TAX_COMPLIANCE").citations)


def test_unrecognised_requirements_are_reported() -> None:
    learned(TAX, "Something never seen before", "Another strange thing")
    refresh()
    note = "2 requirements of the learned tenders matched no item and are not counted."
    assert note in newest().notes


def test_a_new_type_is_counted_over_the_learned_tenders_only() -> None:
    # The 21 analyses were never searched for it, so "1 of 23" would be wrong.
    learned(LICENCE)
    learned(TAX)
    refresh()
    item = entry("PROFESSIONAL_BODY")
    assert item.frequency == "1 of 2"
    assert item.item == "Professional body"
    assert item.status == "UNKNOWN"
    assert ComplianceItem.objects.get(pk="PROFESSIONAL_BODY").held is None


def test_a_new_type_in_three_tenders_of_a_month_is_alerted_once() -> None:
    learned(LICENCE, learned_at=timezone.now() - timedelta(days=60))
    learned(LICENCE)
    learned(LICENCE)
    refresh()
    assert not Notification.objects.exists()
    learned(LICENCE)
    refresh()
    refresh()
    alerts = Notification.objects.filter(template="catalogue_new_items")
    assert sorted(alerts.values_list("channel", "status")) == [
        ("email", "PENDING"),
        ("telegram", "PENDING"),
    ]
    assert "Professional body (3 tenders)" in alerts[0].payload["text"]
