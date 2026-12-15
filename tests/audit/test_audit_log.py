"""The audit log (§16, §12.3): one row per action, old → new for register changes, rows that
cannot be changed through the models, and a tender's history in time order."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.db import IntegrityError, transaction

from tenderscout.audit import (
    SYSTEM,
    Action,
    record,
    save_register_row,
    tender_history,
)
from tenderscout.db.append_only import AppendOnlyError
from tenderscout.db.models import AuditLog, ComplianceItem, StaffProfile
from tests.db.factories import make_document, make_tender

pytestmark = [pytest.mark.fr("FR-004"), pytest.mark.django_db]

OWNER = "telegram:owner"
IMPOSTOR = "someone else"


def _row(**values: Any) -> AuditLog:
    defaults: dict[str, Any] = {
        "actor": SYSTEM,
        "action": Action.CRAWL,
        "entity": "crawl_run",
        "entity_id": "1",
    }
    return AuditLog.objects.create(**(defaults | values))


# One row per action ---------------------------------------------------------------------

ACTIONS: list[tuple[Action, str, str, dict[str, Any]]] = [
    (Action.CRAWL, SYSTEM, "page", {"portal": "PPIP", "status": 200}),
    (Action.DOWNLOAD, SYSTEM, "document", {"sha256": "a" * 64, "size_bytes": 10}),
    (Action.EXTRACTION, SYSTEM, "document", {"requirements": 41}),
    (Action.DECISION, OWNER, "tender", {"decision": "PURSUE", "reason": "Fits"}),
    (Action.REGISTER_CHANGE, OWNER, "compliance_item", {"changes": {}}),
    (Action.MESSAGE, SYSTEM, "notification", {"channel": "email"}),
]


def test_the_listed_actions_are_all_covered() -> None:
    assert {a[0] for a in ACTIONS} == set(Action)


@pytest.mark.parametrize(
    ("action", "actor", "entity", "details"), ACTIONS, ids=[a[0].value for a in ACTIONS]
)
def test_each_audited_action_writes_exactly_one_row(
    action: Action, actor: str, entity: str, details: dict[str, Any]
) -> None:
    before = datetime.now(UTC) - timedelta(minutes=1)
    record(action, actor=actor, entity=entity, entity_id=7, details=details)

    row = AuditLog.objects.get()  # exactly one
    assert (row.actor, row.action, row.entity) == (actor, action.value, entity)
    assert row.entity_id == "7"
    assert row.details == details
    assert before < row.at < datetime.now(UTC) + timedelta(minutes=1)


def test_details_may_hold_dates_and_exact_decimals() -> None:
    record(
        Action.DECISION,
        actor=OWNER,
        entity="tender",
        entity_id=1,
        details={"closes": date(2027, 1, 15), "value": Decimal("45000000.00")},
    )
    assert AuditLog.objects.get().details == {
        "closes": "2027-01-15",
        "value": "45000000.00",
    }


@pytest.mark.parametrize("blank", ["", "  ", None])
@pytest.mark.parametrize("missing", ["actor", "entity", "entity_id"])
def test_a_row_without_who_or_what_is_refused(missing: str, blank: str | None) -> None:
    values: dict[str, Any] = {"actor": OWNER, "entity": "tender", "entity_id": "1"}
    with pytest.raises(ValueError, match=f"needs: {missing}$"):
        record(Action.DECISION, **(values | {missing: blank}))
    assert not AuditLog.objects.exists()


def test_the_row_is_rolled_back_with_the_change_it_describes() -> None:
    with pytest.raises(RuntimeError, match="stop"), transaction.atomic():
        record(Action.DECISION, actor=OWNER, entity="tender", entity_id=1)
        assert AuditLog.objects.count() == 1
        raise RuntimeError("stop")
    assert not AuditLog.objects.exists()


# Register changes -----------------------------------------------------------------------


def test_compliance_register_change_records_old_and_new_value() -> None:
    ComplianceItem.objects.create(
        key="TAX_COMPLIANCE", held=False, valid_until=date(2026, 6, 30)
    )
    item = ComplianceItem.objects.get(key="TAX_COMPLIANCE")
    item.held = True
    item.valid_until = date(2027, 6, 30)
    item.updated_by = OWNER
    save_register_row(item, actor=OWNER)

    item.refresh_from_db()
    assert (item.held, item.valid_until) == (True, date(2027, 6, 30))
    row = AuditLog.objects.get()
    assert (row.actor, row.action) == (OWNER, "REGISTER_CHANGE")
    assert (row.entity, row.entity_id) == ("compliance_item", "TAX_COMPLIANCE")
    # Only what changed; who and when are the row's own actor and at.
    assert row.details == {
        "changes": {
            "held": {"old": False, "new": True},
            "valid_until": {"old": "2026-06-30", "new": "2027-06-30"},
        }
    }


def test_a_new_register_item_records_null_as_the_old_value() -> None:
    save_register_row(
        ComplianceItem(key="TURNOVER_AVG_3Y", number_value=45_000_000), actor=OWNER
    )
    assert AuditLog.objects.get().details == {
        "changes": {
            "key": {"old": None, "new": "TURNOVER_AVG_3Y"},
            "number_value": {"old": None, "new": "45000000.00"},
        }
    }


def test_the_old_value_comes_from_the_database_not_from_a_stale_object() -> None:
    ComplianceItem.objects.create(key="ISO_27001", held=None)
    stale = ComplianceItem.objects.get(key="ISO_27001")
    ComplianceItem.objects.filter(key="ISO_27001").update(held=True)
    stale.held = False
    save_register_row(stale, actor=OWNER)
    assert AuditLog.objects.get().details == {
        "changes": {"held": {"old": True, "new": False}}
    }


def test_saving_a_register_row_without_a_change_writes_no_audit_row() -> None:
    item = ComplianceItem.objects.create(key="KRA_PIN", held=True)
    assert save_register_row(item, actor=OWNER) is None
    assert not AuditLog.objects.exists()


def test_a_register_change_without_an_actor_is_not_saved() -> None:
    item = ComplianceItem.objects.create(key="KRA_PIN", held=True)
    item.held = False
    with pytest.raises(ValueError, match="actor"):
        save_register_row(item, actor="")
    item.refresh_from_db()
    assert item.held is True


def test_staff_profiles_use_the_same_call() -> None:
    profile = StaffProfile(code="PM-1", certifications={"PMP": False})
    save_register_row(profile, actor=OWNER)
    profile.certifications = {"PMP": True}
    save_register_row(profile, actor=OWNER)
    assert AuditLog.objects.count() == 2
    last = AuditLog.objects.order_by("id").last()
    assert last is not None
    assert (last.entity, last.entity_id) == ("staff_profile", str(profile.pk))
    assert last.details == {
        "changes": {"certifications": {"old": {"PMP": False}, "new": {"PMP": True}}}
    }


# Append-only ----------------------------------------------------------------------------


def _save_again(row: AuditLog) -> None:
    row.actor = IMPOSTOR
    row.save()


def _forced_update(row: AuditLog) -> None:
    AuditLog(pk=row.pk, actor=IMPOSTOR).save(force_update=True)


def _bulk_update(row: AuditLog) -> None:
    row.actor = IMPOSTOR
    AuditLog.objects.bulk_update([row], ["actor"])


def _upsert(row: AuditLog) -> None:
    AuditLog.objects.bulk_create(
        [AuditLog(pk=row.pk, actor=IMPOSTOR)],
        update_conflicts=True,
        update_fields=["actor"],
        unique_fields=["id"],
    )


def _update_or_create(row: AuditLog) -> None:
    AuditLog.objects.update_or_create(pk=row.pk, defaults={"actor": IMPOSTOR})


FORBIDDEN: dict[str, Callable[[AuditLog], Any]] = {
    "save": _save_again,
    "force_update": _forced_update,
    "bulk_update": _bulk_update,
    "upsert": _upsert,
    "update_or_create": _update_or_create,
    "manager.update": lambda row: AuditLog.objects.update(actor=IMPOSTOR),
    "queryset.update": lambda row: AuditLog.objects.filter(pk=row.pk).update(
        actor=IMPOSTOR
    ),
    "delete": lambda row: row.delete(),
    "queryset.delete": lambda row: AuditLog.objects.filter(pk=row.pk).delete(),
}


@pytest.mark.parametrize("attempt", FORBIDDEN.values(), ids=FORBIDDEN.keys())
def test_audit_rows_cannot_be_updated_or_deleted(
    attempt: Callable[[AuditLog], Any],
) -> None:
    row = _row()
    # The savepoint keeps the test's own transaction usable: bulk_update() opens one.
    with pytest.raises(AppendOnlyError), transaction.atomic():
        attempt(row)
    assert AuditLog.objects.get().actor == SYSTEM


def test_a_new_object_with_an_existing_id_does_not_overwrite_the_row() -> None:
    row = _row()
    with pytest.raises(IntegrityError), transaction.atomic():
        AuditLog(pk=row.pk, actor=IMPOSTOR).save()
    assert AuditLog.objects.get().actor == SYSTEM


def test_new_rows_may_still_be_written_in_bulk() -> None:
    AuditLog.objects.bulk_create([AuditLog(actor=SYSTEM), AuditLog(actor=OWNER)])
    assert AuditLog.objects.count() == 2


# History of one tender ------------------------------------------------------------------


def test_audit_rows_outlive_the_tender_they_describe() -> None:
    tender = make_tender()
    tender_id = tender.pk
    record(Action.DECISION, actor=OWNER, entity="tender", entity_id=tender_id)
    tender.delete()
    assert tender_history(tender_id).count() == 1


def test_query_by_tender_returns_its_full_history_in_time_order() -> None:
    tender, other = make_tender(), make_tender()
    start = datetime(2026, 1, 2, tzinfo=UTC)
    mine = {"tender_id": tender.pk}
    # Written out of order on purpose: time decides, then the order of writing.
    _row(at=start + timedelta(hours=3), action="MESSAGE", details=mine)
    _row(at=start, action="CRAWL", entity="tender", entity_id=str(tender.pk))
    _row(at=start + timedelta(hours=2), action="EXTRACTION", details=mine)
    _row(at=start + timedelta(hours=2), action="DECISION", details=mine)
    _row(at=start + timedelta(hours=1), action="DOWNLOAD", details=mine)
    # Not this tender's: another tender, and another table's row with the same id.
    _row(at=start, entity="tender", entity_id=str(other.pk))
    _row(at=start, details={"tender_id": other.pk})
    _row(at=start, entity="document", entity_id=str(tender.pk))

    assert [r.action for r in tender_history(tender.pk)] == [
        "CRAWL",
        "DOWNLOAD",
        "EXTRACTION",
        "DECISION",
        "MESSAGE",
    ]


def test_rows_about_other_things_join_a_tender_history_by_tender_id() -> None:
    tender = make_tender()
    document = make_document(tender)
    record(
        Action.DOWNLOAD,
        actor=SYSTEM,
        entity="document",
        entity_id=document.pk,
        tender_id=tender.pk,
        details={"file": "tender.pdf"},
    )
    row = tender_history(tender.pk).get()
    assert (row.entity, row.entity_id) == ("document", str(document.pk))
    assert row.details == {"file": "tender.pdf", "tender_id": tender.pk}
