"""Looks after the sealed data as a whole (ADR 0052): is everything sealed, and with the present key?
And after the key was changed: seal everything again with the new one."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from typing import Any

from django.apps import apps
from django.db import models, transaction
from django.db.models.functions import Cast

from common.crypto import PREFIX, CannotDecrypt, Cipher, cipher_from_settings
from tenderscout.db.models import AuditLog, Notification
from tenderscout.db.private import SEALED, EncryptedField, PrivateJSONField

# The tables whose old and new values the audit log holds (`audit.save_register_row`).
REGISTERS = ("compliance_item", "staff_profile", "staff_commitment", "pe_registration")
# What the register tells people (`compliance.alerts`).
REGISTER_ALERTS = (
    "compliance_expiry",
    "compliance_date_missing",
    "compliance_tender_gap",
)


def problems() -> list[str]:
    """One line per column and kind of problem, with the number of values, never the values."""
    cipher, found = cipher_from_settings(), Counter[tuple[str, str]]()
    for field, _, raw in _column_values():
        found[field.purpose, _problem(cipher, raw, field.purpose)] += 1
    for column, _, row in _json_values():
        # The whole row, or the one value in it that must be sealed and is not.
        for sealed in _sealed_in(row) or [""]:
            found[column.purpose, _problem(cipher, sealed, column.purpose)] += 1
    return [
        f"{place}: {count} {problem}"
        for (place, problem), count in sorted(found.items())
        if problem
    ]


@transaction.atomic
def seal_again() -> int:
    """Seal every value with the first key; return how many values or rows were not yet."""
    cipher, changed = cipher_from_settings(), 0
    for field, pk, raw in _column_values():
        if cipher.is_current(raw):
            continue
        plain = cipher.open(raw, field.purpose)
        new = models.Value(cipher.seal(plain, field.purpose), models.TextField())
        field.model._base_manager.filter(pk=pk).update(**{field.name: new})
        changed += 1
    for column, pk, row in _json_values():
        if all(cipher.is_current(sealed) for sealed in _sealed_in(row) or [""]):
            continue
        # The audit log is append-only for everything but this: what it says stays the same.
        rows = column.model._base_manager
        [value] = rows.filter(pk=pk).values_list(column.name, flat=True)
        rows.filter(pk=pk).update(**{column.name: value})
        changed += 1
    return changed


def _problem(cipher: Cipher, sealed: str, purpose: str) -> str:
    if not sealed.startswith(PREFIX):
        return "not encrypted"
    try:
        cipher.open(sealed, purpose)
    except CannotDecrypt:
        return "cannot be opened with the keys that are set"
    return "" if cipher.is_current(sealed) else "encrypted with an older key"


def _column_values() -> Iterator[tuple[EncryptedField, Any, str]]:
    for model in apps.get_app_config("tenderscout").get_models():
        for field in model._meta.concrete_fields:
            if isinstance(field, EncryptedField):
                raw = Cast(field.name, models.TextField())
                rows = model._base_manager.annotate(raw=raw).exclude(raw=None)
                for pk, value in rows.values_list("pk", "raw").iterator():
                    yield field, pk, value


def _json_values() -> Iterator[tuple[PrivateJSONField, Any, Any]]:
    """The rows that hold something sealed, or should."""
    logs = AuditLog._base_manager.filter(
        entity__in=REGISTERS, details__has_key="changes"
    )
    alerts = Notification._base_manager.filter(template__in=REGISTER_ALERTS)
    for rows, name in ((logs, "details"), (alerts, "payload")):
        field = rows.model._meta.get_field(name)
        assert isinstance(field, PrivateJSONField)  # noqa: S101 - for the type checker
        raw = Cast(name, models.JSONField())
        for pk, value in rows.annotate(raw=raw).values_list("pk", "raw").iterator():
            yield field, pk, value


def _sealed_in(raw: Any) -> list[str]:
    values = raw.values() if isinstance(raw, dict) else []
    return [one[SEALED] for one in values if isinstance(one, dict) and SEALED in one]
