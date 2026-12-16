"""Expiry alerts, the monthly prompt, and tenders that close after an item runs out (§12.3)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import pytest
from django.utils import timezone

from tenderscout.compliance import check_register, comply
from tenderscout.compliance.items import ITEMS
from tenderscout.db.models import ComplianceItem, Notification, TenderDecision
from tenderscout.tasks import process
from tests.db.factories import make_tender

pytestmark = [pytest.mark.fr("FR-026"), pytest.mark.django_db]

UNTIL = date(2027, 6, 30)
BOTH = [("email", "COMPLIANCE_OFFICER"), ("telegram", "OWNER")]


def hold(key: str = "TAX_COMPLIANCE", **values: Any) -> None:
    ComplianceItem.objects.create(key=key, held=True, **values)


def sent(template: str) -> list[dict[str, Any]]:
    """The payloads, after checking that each went to both people and waits for its sender."""
    rows = list(Notification.objects.filter(template=template).order_by("id"))
    assert {r.status for r in rows} <= {"PENDING"}
    for_owner = [r.payload for r in rows if r.channel == "telegram"]
    assert [r.payload for r in rows if r.channel == "email"] == for_owner
    assert sorted({(r.channel, r.recipient) for r in rows}) in ([], BOTH)
    return for_owner


def pursue(closes: date, decision: str = "PURSUE", **values: Any) -> Any:
    at = timezone.make_aware(datetime(closes.year, closes.month, closes.day, 11))  # noqa: DTZ001
    tender = make_tender(closing_at=at, **values)
    TenderDecision.objects.create(tender=tender, decision=decision, decided_by="OWNER")
    return tender


# 30, 14 and 3 days before --------------------------------------------------------------------


def test_expiry_alerts_fire_at_30_14_and_3_days() -> None:
    hold(valid_until=UNTIL)
    fired = {}
    for left in range(40, -3, -1):
        before = len(sent("compliance_expiry"))
        check_register(UNTIL - timedelta(days=left))
        new = sent("compliance_expiry")[before:]
        if new:
            fired[left] = [p["text"] for p in new]
    assert list(fired) == [30, 14, 3]
    assert fired[30] == [
        "TAX_COMPLIANCE runs out on 30/06/2027, in 30 days. Renew it, then send "
        "/comply TAX_COMPLIANCE true <new date>."
    ]


def test_a_check_that_was_missed_is_made_up_for_once() -> None:
    hold(valid_until=UNTIL)
    check_register(
        UNTIL - timedelta(days=12)
    )  # the nights of 30 and 14 days were missed
    check_register(UNTIL - timedelta(days=11))
    assert [p["days_before"] for p in sent("compliance_expiry")] == [14]


def test_a_renewed_item_is_alerted_again_for_its_new_date() -> None:
    hold(valid_until=UNTIL)
    check_register(UNTIL - timedelta(days=30))
    later = date(2028, 6, 30)
    ComplianceItem.objects.update(valid_until=later)
    check_register(UNTIL)
    check_register(later - timedelta(days=30))
    dates = [p["runs_out"] for p in sent("compliance_expiry")]
    assert dates == ["2027-06-30", "2028-06-30"]


def test_only_items_we_hold_are_alerted() -> None:
    ComplianceItem.objects.create(key="ISO_9001", held=False, valid_until=UNTIL)
    ComplianceItem.objects.create(key="ISO_27001", held=None, valid_until=UNTIL)
    check_register(UNTIL - timedelta(days=3))
    assert not Notification.objects.exists()


def test_a_cr12_needs_a_fresh_copy_six_months_after_its_issue_date() -> None:
    hold("CR12", issued_on=date(2026, 12, 30))
    check_register(date(2027, 5, 30))
    assert not Notification.objects.exists()
    check_register(date(2027, 5, 31))
    [payload] = sent("compliance_expiry")
    assert "CR12 is 6 months old on 30/06/2027" in payload["text"]
    assert "fresh copy" in payload["text"]


# Items without a date ------------------------------------------------------------------------


def test_items_without_a_date_get_one_prompt_a_month() -> None:
    hold()
    for day in (date(2027, 1, 5), date(2027, 1, 6), date(2027, 1, 31)):
        check_register(day)
    [prompt] = sent("compliance_date_missing")
    assert prompt["text"] == (
        "Is TAX_COMPLIANCE still valid? Add the valid-until date for automatic reminders."
    )
    check_register(date(2027, 2, 1))
    assert len(sent("compliance_date_missing")) == 2


def test_the_prompts_of_a_night_are_one_message() -> None:
    hold("TAX_COMPLIANCE")
    hold("CR12")
    check_register(date(2027, 1, 5))
    hold("ODPC_REGISTRATION")
    check_register(date(2027, 1, 6))
    first, second = sent("compliance_date_missing")
    assert first["keys"] == ["CR12", "TAX_COMPLIANCE"]
    assert "When was CR12 issued?" in first["text"]
    assert second["keys"] == ["ODPC_REGISTRATION"]


def test_items_that_never_expire_or_are_not_held_get_no_prompt() -> None:
    hold("KRA_PIN")
    hold("COMPANY_PROFILE")
    hold("NEMA_LICENCE")  # not in the blueprint's table: nobody said it runs out
    ComplianceItem.objects.create(key="ISO_9001", held=False)
    ComplianceItem.objects.create(key="ISO_27001", held=None)
    hold("TAX_COMPLIANCE", valid_until=UNTIL)
    check_register(date(2027, 1, 5))
    assert not Notification.objects.exists()


def test_the_egp_registration_is_checked_once_a_year() -> None:
    hold("EGP_SUPPLIER_REG")
    today = timezone.localdate()
    check_register(today + timedelta(days=364))
    assert not Notification.objects.exists()
    check_register(today + timedelta(days=366))
    [prompt] = sent("compliance_date_missing")
    assert "Is EGP_SUPPLIER_REG still valid?" in prompt["text"]


def test_only_dated_items_of_the_blueprint_are_prompted() -> None:
    assert {key for key, item in ITEMS.items() if item.prompt_after_days is not None} == {
        "CR12", "TAX_COMPLIANCE", "SINGLE_BUSINESS_PERMIT", "AGPO_CERT",
        "ICTA_ACCREDITATION", "ISO_9001", "ISO_27001", "ODPC_REGISTRATION",
        "BID_SECURITY_FACILITY", "EGP_SUPPLIER_REG",
    }  # fmt: skip


# Tenders we are pursuing ---------------------------------------------------------------------


def test_a_pursued_tender_that_closes_after_the_date_is_alerted_once() -> None:
    hold(valid_until=UNTIL)
    tender = pursue(UNTIL + timedelta(days=1), tender_ref="X/12/2027")
    today = UNTIL - timedelta(days=60)
    check_register(today)
    check_register(today)
    [payload] = sent("compliance_tender_gap")
    assert payload["text"] == (
        "X/12/2027 closes on 01/07/2027, but TAX_COMPLIANCE runs out on 30/06/2027. "
        "Renew it before the tender closes."
    )
    rows = Notification.objects.filter(template="compliance_tender_gap")
    assert {r.tender_id for r in rows} == {tender.pk}


def test_a_cr12_that_is_too_old_on_the_closing_date_is_alerted() -> None:
    hold("CR12", issued_on=date(2026, 12, 30))
    pursue(date(2027, 7, 1), tender_ref="X/12/2027")
    check_register(date(2027, 5, 1))
    [payload] = sent("compliance_tender_gap")
    assert payload["text"] == (
        "X/12/2027 closes on 01/07/2027, but CR12 will then be more than 6 months old. "
        "Request a fresh copy before the tender closes."
    )


def test_tenders_that_need_no_alert() -> None:
    hold(valid_until=UNTIL)
    late = UNTIL + timedelta(days=9)
    pursue(UNTIL)  # still valid on the closing date
    pursue(late, decision="WATCH")
    pursue(late, status="CANCELLED")
    dropped = pursue(late)
    TenderDecision.objects.create(tender=dropped, decision="SKIP", decided_by="OWNER")
    TenderDecision.objects.create(tender=make_tender(), decision="PURSUE")  # no date
    check_register(UNTIL - timedelta(days=60))
    pursue(late)  # already closed at the next check
    check_register(late + timedelta(days=1))
    assert sent("compliance_tender_gap") == []


def test_a_new_date_is_compared_with_pursued_tenders_at_once() -> None:
    soon = timezone.localdate() + timedelta(days=100)
    pursue(soon + timedelta(days=1), title="Supply of a system")
    comply(f"/comply TAX_COMPLIANCE true {soon:%d/%m/%Y}", actor="OWNER")
    [payload] = sent("compliance_tender_gap")
    assert payload["text"].startswith("Supply of a system closes on")


# The nightly job -----------------------------------------------------------------------------


def test_the_2330_job_checks_the_register() -> None:
    hold(valid_until=timezone.localdate() + timedelta(days=3))
    process.portfolio_reindex.apply(throw=True)
    assert [p["days_before"] for p in sent("compliance_expiry")] == [3]
