"""Rows written before FR-048 are encrypted by the migration, and readable again when it is undone."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from tenderscout.db.models import (
    AuditLog,
    ComplianceItem,
    Notification,
    PeRegistration,
    RequirementMatch,
    StaffProfile,
)
from tests.security.raw import in_database

pytestmark = [pytest.mark.fr("FR-048"), pytest.mark.django_db(transaction=True)]

BEFORE = [("tenderscout", "0005_method_checklists")]
AFTER = [("tenderscout", "0006_encrypt_private_data")]
CHANGES = {"held": {"old": None, "new": "Grade three"}}


def _migrate(target: list[tuple[str, str]]) -> Any:
    executor = MigrationExecutor(connection)
    executor.migrate(target)
    return executor.loader.project_state(target).apps


@pytest.fixture
def migrated_back() -> Any:
    """The schema as it was before, and after the test the present one again."""
    yield _migrate(BEFORE)
    _migrate(AFTER)


def _fill(apps: Any) -> None:
    def rows(name: str) -> Any:
        return apps.get_model("tenderscout", name).objects

    rows("ComplianceItem").create(
        key="TAX_COMPLIANCE",
        held=True,
        valid_until=date(2027, 6, 30),
        number_value=Decimal("12.50"),
        text_value="Grade three",
    )
    rows("StaffProfile").create(
        code="PM-1", years_experience=12, certifications={"PMP": True}
    )
    rows("PeRegistration").create(status="APPLIED")
    rows("RequirementMatch").create(status="MET")
    rows("AuditLog").create(entity="compliance_item", details={"changes": CHANGES})
    rows("AuditLog").create(entity="known_template", details={"changes": CHANGES})
    rows("Notification").create(
        template="compliance_expiry", payload={"text": "Grade three", "attempts": 1}
    )


def test_rows_are_encrypted_by_the_migration_and_back(migrated_back: Any) -> None:
    _fill(migrated_back)

    _migrate(AFTER)
    for table in ("compliance_item", "staff_profile", "notification"):
        raw = in_database(table)
        assert "enc:v1:" in raw
        assert not any(x in raw for x in ("Grade", "2027-06-30", "PMP", "12.50"))
    item = ComplianceItem.objects.get()
    assert (item.held, item.valid_until) == (True, date(2027, 6, 30))
    assert (item.number_value, item.text_value) == (Decimal("12.50"), "Grade three")
    profile = StaffProfile.objects.get()
    assert (profile.years_experience, profile.available) == (12, True)
    assert profile.certifications == {"PMP": True}
    assert PeRegistration.objects.get().status == "APPLIED"
    assert RequirementMatch.objects.get().status == "MET"
    assert [row.details["changes"] for row in AuditLog.objects.all()] == [CHANGES] * 2
    assert in_database("audit_log").count("Grade three") == 1  # the template's, public
    payload = Notification.objects.get().payload
    assert (payload["text"], payload["attempts"]) == ("Grade three", 1)

    apps = _migrate(BEFORE)
    old_item = apps.get_model("tenderscout", "ComplianceItem").objects.get()
    assert (old_item.held, old_item.number_value) == (True, Decimal("12.50"))
    old_profile = apps.get_model("tenderscout", "StaffProfile").objects.get()
    assert (old_profile.available, old_profile.certifications) == (True, {"PMP": True})
    assert "enc:v1:" not in in_database("audit_log") + in_database("notification")
