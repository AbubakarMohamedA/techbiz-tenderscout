"""Our status, our staff profiles and the registration tracker are unreadable in the database
without the key (§12.3, §16), and so are their copies in the audit log and in messages."""

from __future__ import annotations

import base64
import dataclasses
import os
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from django.core.exceptions import FieldError
from django.core.management import CommandError, call_command
from django.db import IntegrityError, connection

from common.crypto import CannotDecrypt, Cipher, KeyMissing, parse_keys
from tenderscout.audit import save_register_row
from tenderscout.compliance import check_register, comply, staff
from tenderscout.db.models import (
    AuditLog,
    ComplianceItem,
    EligibilityAssessment,
    Notification,
    PeRegistration,
    RequirementMatch,
    StaffProfile,
    TenderScore,
)
from tests.db.factories import make_tender
from tests.security.raw import in_database

pytestmark = [pytest.mark.fr("FR-048"), pytest.mark.django_db]


def new_key() -> str:
    return base64.b64encode(os.urandom(32)).decode()


def use_key(settings: Any, text: str) -> None:
    env = settings.TENDERSCOUT_ENV
    services = dataclasses.replace(env.services, data_encryption_key=text)
    settings.TENDERSCOUT_ENV = dataclasses.replace(env, services=services)


def test_encrypted_columns_are_not_readable_in_the_database_without_the_key(
    settings: Any,
) -> None:
    comply('/comply ICTA_ACCREDITATION true 31/03/2027 "Grade three"', actor="OWNER")
    comply("/comply TURNOVER_AVG_3Y 45000000", actor="OWNER")
    staff('/staff PM-1 "Project Manager" masters 12 PMP=true', actor="OWNER")
    PeRegistration.objects.create(
        status="REGISTERED", category="ICT", valid_to=date(2027, 6, 30), notes="by post"
    )
    everything = "".join(
        in_database(table)
        for table in (
            "compliance_item",
            "staff_profile",
            "pe_registration",
            "audit_log",
        )
    )
    for private in (
        "2027-03-31", "Grade three", "45000000", "Project Manager", "masters", "PMP",
        ",REGISTERED,", "2027-06-30", "by post",
    ):  # fmt: skip
        assert private not in everything, private
    # With the key the bot reads them as before.
    item = ComplianceItem.objects.get(pk="ICTA_ACCREDITATION")
    assert (item.held, item.valid_until) == (True, date(2027, 3, 31))
    figure = ComplianceItem.objects.get(pk="TURNOVER_AVG_3Y").number_value
    assert str(figure) == "45000000.00"
    profile = StaffProfile.objects.get(code="PM-1")
    assert (profile.years_experience, profile.certifications) == (12, {"PMP": True})
    # With another key nobody does, and the error does not say what was there.
    use_key(settings, new_key())
    with pytest.raises(CannotDecrypt, match=r"compliance_item\.") as refused:
        ComplianceItem.objects.get(pk="ICTA_ACCREDITATION")
    assert "enc:" not in str(refused.value)


def test_yes_and_no_look_the_same() -> None:
    ComplianceItem.objects.create(key="ISO_9001", held=True)
    ComplianceItem.objects.create(key="ISO_27001", held=False)
    with connection.cursor() as cursor:
        cursor.execute("SELECT held FROM compliance_item")
        stored = [row[0] for row in cursor.fetchall()]
    assert len({len(value) for value in stored}) == 1
    assert len({*stored}) == 2


def test_what_is_derived_from_the_register_is_sealed_too() -> None:
    tender = make_tender()
    ComplianceItem.objects.create(key="ISO_9001", held=False)
    assessment = EligibilityAssessment.objects.create(
        tender=tender, verdict="NOT_ELIGIBLE", summary="ISO 9001 is not held"
    )
    RequirementMatch.objects.create(
        assessment=assessment,
        status="NOT_MET",
        evidence_compliance_key_id="ISO_9001",
        explanation="register: not held",
    )
    TenderScore.objects.create(tender=tender, breakdown={"criteria": ["we lack it"]})
    everything = "".join(
        in_database(table)
        for table in ("eligibility_assessment", "requirement_match", "tender_score")
    )
    for private in ("not held", "NOT_MET", "we lack it"):
        assert private not in everything
    match = RequirementMatch.objects.get()
    assert (match.status, match.explanation) == ("NOT_MET", "register: not held")
    assert TenderScore.objects.get().breakdown == {"criteria": ["we lack it"]}


def test_the_audit_log_keeps_old_and_new_values_sealed() -> None:
    comply("/comply TAX_COMPLIANCE true 30/06/2027", actor="OWNER")
    row = AuditLog.objects.filter(entity_id="TAX_COMPLIANCE").latest("id")
    assert row.details["changes"]["valid_until"] == {"old": None, "new": "2027-06-30"}
    assert "valid_until" not in in_database("audit_log")


def test_register_alerts_are_sealed_in_the_messages_table_and_told_once() -> None:
    comply("/comply TAX_COMPLIANCE true 30/06/2027", actor="OWNER")
    for _ in range(2):
        check_register(date(2027, 6, 20))
    rows = list(Notification.objects.filter(template="compliance_expiry"))
    assert len(rows) == 2  # one for Telegram, one for e-mail
    assert "TAX_COMPLIANCE runs out on 30/06/2027" in rows[0].payload["text"]
    assert "TAX_COMPLIANCE" not in in_database("notification")
    # Claiming and retrying a message saves it again: it stays sealed.
    rows[0].payload = rows[0].payload | {"attempts": 1}
    rows[0].save()
    assert "TAX_COMPLIANCE" not in in_database("notification")


def test_private_columns_cannot_be_searched_in_sql_by_mistake() -> None:
    with pytest.raises(FieldError):
        ComplianceItem.objects.filter(held=True).exists()
    assert not ComplianceItem.objects.filter(held__isnull=False).exists()


def test_only_the_allowed_values_are_stored() -> None:
    with pytest.raises(IntegrityError, match="pe_registration_status_check"):
        PeRegistration.objects.create(status="MAYBE")


def test_the_database_itself_refuses_a_plain_status() -> None:
    with (
        pytest.raises(IntegrityError, match="pe_registration_status_check"),
        connection.cursor() as cursor,
    ):
        cursor.execute("INSERT INTO pe_registration (status) VALUES ('REGISTERED')")


# The key --------------------------------------------------------------------------------------


def test_a_value_cannot_be_moved_to_another_column_or_changed() -> None:
    cipher = Cipher(parse_keys(new_key()))
    sealed = cipher.seal("true", "compliance_item.held")
    assert cipher.open(sealed, "compliance_item.held") == "true"
    with pytest.raises(CannotDecrypt):
        cipher.open(sealed, "staff_profile.available")
    middle = len(sealed) // 2
    other = "A" if sealed[middle] != "A" else "B"
    changed = sealed[:middle] + other + sealed[middle + 1 :]
    for damaged in (changed, sealed[:30], "true", "enc:v1:nonsense"):
        with pytest.raises(CannotDecrypt):
            cipher.open(damaged, "compliance_item.held")


def test_keys_are_32_random_bytes_in_base64() -> None:
    key = new_key()
    url_safe = key.replace("+", "-").replace("/", "_").rstrip("=")
    assert parse_keys(f"{key}\n{url_safe}\n") == parse_keys(url_safe)  # once
    all_the_same = base64.b64encode(b"x" * 32).decode()
    for wrong in ("", "short", "not base64 at all!!", all_the_same):
        with pytest.raises(ValueError, match="32 random bytes") as refused:
            parse_keys(wrong)
        assert not wrong or wrong not in str(refused.value)


def test_without_a_key_nothing_private_is_stored(settings: Any) -> None:
    use_key(settings, "")
    ComplianceItem.objects.create(key="ISO_27001")  # unknown: nothing to hide
    with pytest.raises(KeyMissing, match="DATA_ENCRYPTION_KEY_FILE"):
        ComplianceItem.objects.create(key="ISO_9001", held=True)


def test_the_key_is_rotated(settings: Any, capsys: pytest.CaptureFixture[str]) -> None:
    old, new = new_key(), new_key()
    use_key(settings, old)
    row = ComplianceItem(key="TAX_COMPLIANCE", held=True, valid_until=date(2027, 6, 30))
    save_register_row(row, actor="OWNER")
    check_register(date(2027, 6, 20))
    use_key(settings, f"{new}\n{old}")  # the new key first; the old one still opens
    with pytest.raises(CommandError, match="older key"):
        call_command("data_encryption", "check")
    call_command("data_encryption", "rotate")
    use_key(settings, new)  # the old key is thrown away
    call_command("data_encryption", "check")
    assert ComplianceItem.objects.get().valid_until == date(2027, 6, 30)
    changes = AuditLog.objects.get(entity="compliance_item").details["changes"]
    assert changes["held"]["new"] is True
    assert "runs out" in Notification.objects.all()[0].payload["text"]
    output = capsys.readouterr().out
    assert new not in output
    assert "2027" not in output


def test_the_check_finds_plain_text() -> None:
    ComplianceItem.objects.create(key="ISO_9001")
    with connection.cursor() as cursor:
        cursor.execute("UPDATE compliance_item SET held = 'true'")
        cursor.execute(
            "INSERT INTO audit_log (actor, action, entity, entity_id, details) VALUES"
            " ('OWNER', 'REGISTER_CHANGE', 'compliance_item', 'X', %s)",
            ['{"changes": {"held": 1}}'],
        )
    with pytest.raises(CommandError) as found:
        call_command("data_encryption", "check")
    assert "compliance_item.held: 1 not encrypted" in str(found.value)
    assert "audit_log.details: 1 not encrypted" in str(found.value)


def test_values_keep_their_type_and_precision() -> None:
    row = ComplianceItem(key="TURNOVER_AVG_3Y", number_value=Decimal("12.3"))
    row.save()
    row.refresh_from_db()
    assert str(row.number_value) == "12.30"  # as numeric(18,2) gives it
    StaffProfile.objects.create(code="PM-1")
    assert StaffProfile.objects.get().available is True  # its default
