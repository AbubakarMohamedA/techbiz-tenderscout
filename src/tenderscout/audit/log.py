"""Write and read the audit log (§16, ADR 0010).

Every crawl, download, extraction, decision, register change and message calls `record()` once
(register changes through `save_register_row()`). The row joins the caller's transaction, so a
change and its audit row are saved together or not at all. Anything that already happened outside
the database (a page read, a message sent) is recorded outside a transaction that may roll back.

Never put secrets, message bodies, staff names or contact details in `details`: rows cannot be
corrected afterwards.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from enum import StrEnum
from typing import Any

from django.core.serializers.json import DjangoJSONEncoder
from django.db import models, transaction
from django.db.models import Q, QuerySet

from tenderscout.db.models import AuditLog
from tenderscout.db.private import private

SYSTEM = "SYSTEM"  # the actor when the bot acts by itself

# Who and when are the audit row's own `actor` and `at`.
_NOT_A_CHANGE = {"updated_at", "updated_by"}


class Action(StrEnum):
    CRAWL = "CRAWL"
    DOWNLOAD = "DOWNLOAD"
    EXTRACTION = "EXTRACTION"
    DECISION = "DECISION"
    REGISTER_CHANGE = "REGISTER_CHANGE"
    MESSAGE = "MESSAGE"


def record(  # noqa: PLR0913  (all by name; one per column)
    action: Action,
    *,
    actor: str,
    entity: str,
    entity_id: object,
    tender_id: int | None = None,
    details: Mapping[str, Any] | None = None,
    sealed: Mapping[str, Any] | None = None,
) -> AuditLog:
    """Write one audit row. `entity` is the table name (or "page" for a web page) and
    `entity_id` its key (or URL). Give `tender_id` whenever the action concerns a tender but
    the entity is something else: it puts the row in that tender's history. `sealed` are
    details that are encrypted: our own status, never secrets (ADR 0052)."""
    who_and_what = {"actor": actor, "entity": entity, "entity_id": entity_id}
    missing = [k for k, v in who_and_what.items() if v is None or not str(v).strip()]
    if missing:
        raise ValueError(f"An audit row needs: {', '.join(missing)}")
    values = dict(details or {})
    if tender_id is not None:
        values["tender_id"] = tender_id
    return AuditLog.objects.create(
        actor=actor,
        action=action.value,
        entity=entity,
        entity_id=str(entity_id),
        details=_as_json(values) | _as_private(sealed),
    )


def save_register_row(row: models.Model, *, actor: str) -> AuditLog | None:
    """Save a row of a register (Compliance Register, staff profiles, registrations) and record
    old → new of every column that changed. Returns None, and writes no audit row, when nothing
    changed. Old values are read from the database, locked, not from the object."""
    with transaction.atomic():
        old = _stored_values(row)
        row.save()
        new = _stored_values(row)
        changes = {
            column: {"old": old.get(column), "new": value}
            for column, value in new.items()
            if value != old.get(column)
        }
        if not changes:
            return None
        return record(
            Action.REGISTER_CHANGE,
            actor=actor,
            entity=row._meta.db_table,
            entity_id=row.pk,
            sealed={"changes": changes},
        )


def tender_history(tender_id: int) -> QuerySet[AuditLog]:
    """Everything recorded about one tender, oldest first."""
    about_it = Q(entity="tender", entity_id=str(tender_id))
    return AuditLog.objects.filter(about_it | Q(details__tender_id=tender_id)).order_by(
        "at", "id"
    )


def _stored_values(row: models.Model) -> dict[str, Any]:
    """The row's columns as they are in the database, or {} when it is not there yet."""
    columns = [f.attname for f in row._meta.concrete_fields]
    stored = (
        type(row)
        ._default_manager.select_for_update()
        .filter(pk=row.pk)
        .values(*(c for c in columns if c not in _NOT_A_CHANGE))
        .first()
    )
    return dict(stored or {})


def _as_private(values: Mapping[str, Any] | None) -> dict[str, Any]:
    return {key: private(one) for key, one in _as_json(dict(values or {})).items()}


def _as_json(values: dict[str, Any]) -> Any:
    """Dates as ISO text and decimals as exact text, as jsonb has neither."""
    return json.loads(json.dumps(values, cls=DjangoJSONEncoder))
