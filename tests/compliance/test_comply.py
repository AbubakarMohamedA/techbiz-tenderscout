"""`/comply`, as FR-043 will call it: the text goes in, the reply comes out (§12.3, §14.3).
All values are made up."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from tenderscout.compliance import comply
from tenderscout.db.models import AuditLog, ComplianceItem

pytestmark = [pytest.mark.fr("FR-026"), pytest.mark.django_db]

OWNER = "OWNER"


def send(text: str) -> str:
    return comply(text, actor=OWNER)


def row(key: str) -> ComplianceItem:
    return ComplianceItem.objects.get(pk=key)


def changes(key: str) -> list[AuditLog]:
    """What the owner changed, without the rows the bot adds as unknown."""
    rows = AuditLog.objects.filter(entity="compliance_item", entity_id=key)
    return list(rows.filter(actor=OWNER).order_by("id"))


def test_comply_stores_held_and_the_date_with_an_audit_row() -> None:
    reply = send("/comply TAX_COMPLIANCE true 30/06/2027")

    item = row("TAX_COMPLIANCE")
    assert (item.held, item.valid_until) == (True, date(2027, 6, 30))
    assert item.updated_by == OWNER
    [audit] = changes("TAX_COMPLIANCE")
    assert (audit.action, audit.actor) == ("REGISTER_CHANGE", OWNER)
    assert audit.details == {
        "changes": {
            "held": {"old": None, "new": True},
            "valid_until": {"old": None, "new": "2027-06-30"},
        }
    }
    assert "TAX_COMPLIANCE" in reply
    assert "30/06/2027" in reply


def test_an_unknown_key_is_created_as_unknown() -> None:
    reply = send("/comply NEMA_LICENCE true 30/06/2027")
    item = row("NEMA_LICENCE")
    assert (item.held, item.valid_until) == (None, None)
    assert "NEMA_LICENCE is new" in reply
    [audit] = changes("NEMA_LICENCE")
    assert audit.details == {"changes": {"key": {"old": None, "new": "NEMA_LICENCE"}}}

    send("/comply NEMA_LICENCE true 30/06/2027")
    item = row("NEMA_LICENCE")
    assert (item.held, item.valid_until) == (True, date(2027, 6, 30))


def test_a_mistyped_key_is_answered_with_the_nearest_item() -> None:
    reply = send("/comply TAX_COMPLIANC true")
    assert "Did you mean TAX_COMPLIANCE?" in reply
    assert row("TAX_COMPLIANCE").held is None


def test_text_in_quotes_is_kept() -> None:
    send('/comply ICTA_ACCREDITATION true 31/03/2027 "Systems & Applications, ICTA 3"')
    item = row("ICTA_ACCREDITATION")
    assert (item.held, item.valid_until) == (True, date(2027, 3, 31))
    assert item.text_value == "Systems & Applications, ICTA 3"


def test_quotes_as_phones_type_them_are_accepted() -> None:
    send("/comply AGPO_CERT true “youth” 31/03/2027")
    assert row("AGPO_CERT").text_value == "youth"


def test_a_command_over_two_lines_is_accepted() -> None:
    send("/comply ISO_9001\ntrue 30/06/2027")
    assert row("ISO_9001").valid_until == date(2027, 6, 30)


def test_an_old_cr12_shows_that_a_fresh_copy_is_needed() -> None:
    reply = send("/comply CR12 true 15/01/2020")
    assert "❌ CR12: held, issued 15/01/2020, more than 6 months old" in reply


def test_false_needs_no_date() -> None:
    send("/comply ISO_27001 false")
    assert row("ISO_27001").held is False


@pytest.mark.parametrize("typed", ["45000000", "45,000,000", "45000000.00"])
def test_a_figure_is_stored_as_a_number(typed: str) -> None:
    reply = send(f'/comply TURNOVER_AVG_3Y {typed} "2023 to 2025"')
    item = row("TURNOVER_AVG_3Y")
    assert (item.held, item.number_value) == (None, Decimal("45000000.00"))
    assert item.text_value == "2023 to 2025"
    assert "45,000,000" in reply


def test_the_bid_security_facility_has_a_limit() -> None:
    send("/comply BID_SECURITY_FACILITY true 5000000 30/06/2027")
    item = row("BID_SECURITY_FACILITY")
    assert (item.held, item.number_value) == (True, Decimal(5000000))
    assert item.valid_until == date(2027, 6, 30)


def test_the_date_of_a_cr12_is_its_issue_date() -> None:
    issued = timezone.localdate() - timedelta(days=10)
    reply = send(f"/comply CR12 true {issued:%d/%m/%Y}")
    item = row("CR12")
    assert (item.issued_on, item.valid_until) == (issued, None)
    assert f"issued {issued:%d/%m/%Y}" in reply


def test_a_command_replaces_the_whole_status_and_says_what_it_was() -> None:
    send('/comply ISO_9001 true 30/06/2099 "Software"')
    reply = send("/comply ISO_9001 true")
    item = row("ISO_9001")
    assert (item.held, item.valid_until, item.text_value) == (True, None, None)
    assert "Before: ✅ ISO_9001: held, valid until 30/06/2099, Software" in reply
    assert "no valid-until date recorded" in reply


def test_an_answer_can_be_taken_back() -> None:
    send("/comply ISO_9001 true 30/06/2027")
    send("/comply ISO_9001 unknown")
    assert (row("ISO_9001").held, row("ISO_9001").valid_until) == (None, None)


def test_the_same_answer_again_writes_no_audit_row_but_confirms_it() -> None:
    send("/comply KRA_PIN true")
    long_ago = timezone.now() - timedelta(days=400)
    ComplianceItem.objects.filter(pk="KRA_PIN").update(updated_at=long_ago)
    send("/comply KRA_PIN true")
    assert len(changes("KRA_PIN")) == 1
    confirmed = row("KRA_PIN").updated_at
    assert confirmed is not None
    assert confirmed > long_ago


def test_one_key_shows_one_item_and_changes_nothing() -> None:
    send("/comply KRA_PIN true")
    assert send("/comply kra_pin") == "✅ KRA_PIN: held"
    assert len(changes("KRA_PIN")) == 1


def test_comply_alone_lists_every_item_with_status_and_date() -> None:
    expired = timezone.localdate() - timedelta(days=1)
    send("/comply TAX_COMPLIANCE true 30/06/2099")
    send(f"/comply SINGLE_BUSINESS_PERMIT true {expired:%d/%m/%Y}")
    send("/comply ISO_27001 false")
    send("/comply YEARS_IN_BUSINESS 9")
    send("/comply NEMA_LICENCE")
    lines = send("/comply@TenderScoutBot").splitlines()
    assert "✅ TAX_COMPLIANCE: held, valid until 30/06/2099" in lines
    assert f"❌ SINGLE_BUSINESS_PERMIT: EXPIRED {expired:%d/%m/%Y}" in lines
    assert "❌ ISO_27001: not held" in lines
    assert "✅ YEARS_IN_BUSINESS: 9" in lines
    assert "❓ CR12: unknown" in lines
    assert "❓ NEMA_LICENCE: unknown" in lines


def test_the_minimum_set_of_the_blueprint_is_in_the_list() -> None:
    send("/comply")
    minimum = {
        "CERT_OF_INCORPORATION", "CR12", "KRA_PIN", "TAX_COMPLIANCE", "ETIMS_REGISTERED",
        "SINGLE_BUSINESS_PERMIT", "AGPO_CERT", "ICTA_ACCREDITATION", "ISO_9001", "ISO_27001",
        "ODPC_REGISTRATION", "EGP_SUPPLIER_REG", "AUDITED_ACCOUNTS_YEARS", "TURNOVER_AVG_3Y",
        "YEARS_IN_BUSINESS", "BANK_REFERENCE", "COMPANY_PROFILE", "POWER_OF_ATTORNEY",
        "BID_SECURITY_FACILITY",
    }  # fmt: skip
    rows = ComplianceItem.objects.all()
    assert set(rows.values_list("pk", flat=True)) == minimum
    assert set(rows.values_list("held", flat=True)) == {None}


@pytest.mark.parametrize(
    ("arguments", "problem"),
    [
        ("TAX_COMPLIANCE maybe", "true, false"),
        ("TAX_COMPLIANCE true 31/02/2027", "is not a date"),
        ("TAX_COMPLIANCE true 2027-06-30", "is not a date"),
        ("TAX_COMPLIANCE true 30/06/2027 30/06/2028", "one date"),
        ("TAX_COMPLIANCE false 30/06/2027", "only with true"),
        ("TAX_COMPLIANCE 45000000", "true, false"),
        ("TAX_COMPLIANCE true 45000000", "takes no figure"),
        ("BID_SECURITY_FACILITY true 1 2", "one figure"),
        ("TURNOVER_AVG_3Y true", "needs a figure"),
        ("TURNOVER_AVG_3Y -5", "needs a figure"),
        ("TURNOVER_AVG_3Y 45000000 30/06/2027", "only with true"),
        ("TURNOVER_AVG_3Y 99999999999999999", "too large"),
        ("CR12 true 01/01/2099", "issue date"),
        ('ISO_9001 true "open quote', "quotes"),
        ('ISO_9001 true "one" "two"', "one text"),
        ("ISO_9001 true Software", "quotes"),
        ("ISO-9001 true", "letters, digits"),
        ('ISO_9001 true "mail someone@example.invalid"', "no contact details"),
        ('ISO_9001 true "0700 000 000"', "no contact details"),
        ('ISO_9001 true "certificate 12345678"', "no contact details"),
        (f'ISO_9001 true "{"x" * 121}"', "120"),
    ],
)
def test_a_command_that_is_not_clear_changes_nothing(
    arguments: str, problem: str
) -> None:
    reply = send(f"/comply {arguments}")
    assert problem in reply
    assert "/comply TAX_COMPLIANCE true 30/06/2027" in reply  # how to write it
    assert not AuditLog.objects.filter(actor=OWNER).exists()


def test_a_text_that_is_not_the_command_is_refused() -> None:
    with pytest.raises(ValueError, match="/comply"):
        send("/complyTAX_COMPLIANCE true")
