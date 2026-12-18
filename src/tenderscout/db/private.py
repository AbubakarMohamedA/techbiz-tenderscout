"""Columns that hold our private data sealed (§12.3, §16, ADR 0052).

`EncryptedField` seals a whole column: `text` in PostgreSQL, the base field's type in Python. A
`PrivateJSONField` is a normal `jsonb` column in which single values can be sealed: those marked
with `private()`. They come back marked, so saving the row again seals them again.

Nothing can search or sort by a sealed value in SQL: read the rows and compare in Python.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from django.core.serializers.json import DjangoJSONEncoder
from django.db import IntegrityError, models
from django.db.models.functions import Cast
from django.db.models.lookups import StartsWith

from common.crypto import PREFIX, cipher_from_settings

if TYPE_CHECKING:  # Django's Field is generic for type checkers only
    _Base = models.Field[Any, Any]
    _JsonBase = models.JSONField[Any, Any]
else:
    _Base, _JsonBase = models.Field, models.JSONField

SEALED = "$sealed"  # the only key of a sealed value in a jsonb column


class EncryptedField(_Base):
    """`base_field` sealed. `allowed` are the values that the column's CHECK constraint listed:
    PostgreSQL sees only sealed text, so they are checked here."""

    def __init__(
        self,
        base_field: models.Field[Any, Any],
        allowed: Sequence[str] = (),
        **kwargs: Any,
    ) -> None:
        self.base_field, self.allowed = base_field, tuple(allowed)
        super().__init__(**kwargs)

    def deconstruct(self) -> Any:
        name, path, args, kwargs = super().deconstruct()
        kwargs["base_field"] = self.base_field.clone()
        if self.allowed:
            kwargs["allowed"] = self.allowed
        return name, path, args, kwargs

    def get_internal_type(self) -> str:
        return "TextField"

    def get_lookup(self, lookup_name: str) -> Any:
        return super().get_lookup(lookup_name) if lookup_name == "isnull" else None

    @property
    def purpose(self) -> str:
        return f"{self.model._meta.db_table}.{self.column}"

    def get_prep_value(self, value: Any) -> Any:
        if value is None or hasattr(value, "resolve_expression"):
            return value
        if self.allowed and value not in self.allowed:
            table, column = self.model._meta.db_table, self.column
            raise IntegrityError(f"not allowed by {table}_{column}_check")
        return cipher_from_settings().seal(self.as_text(value), self.purpose)

    def from_db_value(self, value: str | None, *_: Any) -> Any:
        if value is None:
            return None
        return self.from_text(cipher_from_settings().open(value, self.purpose))

    def as_text(self, value: Any) -> str:
        """As PostgreSQL writes a value of the base field's type."""
        if isinstance(self.base_field, models.JSONField):
            return json.dumps(value, cls=DjangoJSONEncoder)
        value = self.base_field.to_python(value)
        if isinstance(value, bool):
            return "true" if value else "false"
        if isinstance(value, Decimal) and isinstance(
            self.base_field, models.DecimalField
        ):
            return str(round(value, self.base_field.decimal_places))
        return value.isoformat() if isinstance(value, date) else str(value)

    def from_text(self, text: str) -> Any:
        if isinstance(self.base_field, models.JSONField):
            return json.loads(text)
        if isinstance(self.base_field, models.BooleanField):
            return text == "true"
        return self.base_field.to_python(text)


def sealed_check(table: str, column: str) -> models.CheckConstraint:
    """`<table>_<column>_check` of the blueprint: no plain text. The field checks the value."""
    text = Cast(models.F(column), models.TextField())
    return models.CheckConstraint(
        condition=StartsWith(text, models.Value(PREFIX)),
        name=f"{table}_{column}_check",
    )


# Values inside jsonb ----------------------------------------------------------------------------


class PrivateText(str):
    __slots__ = ()


class PrivateList(list[Any]):
    pass


class PrivateDict(dict[str, Any]):
    pass


_MARKED = (PrivateText, PrivateList, PrivateDict)


def private(value: str | list[Any] | dict[str, Any]) -> Any:
    """The same value, marked: a PrivateJSONField seals it when it stands at the top level."""
    if isinstance(value, str):
        return PrivateText(value)
    return PrivateList(value) if isinstance(value, list) else PrivateDict(value)


class PrivateJSONField(_JsonBase):
    """`jsonb` whose marked top-level values are sealed."""

    @property
    def purpose(self) -> str:
        return f"{self.model._meta.db_table}.{self.column}"

    def get_db_prep_value(self, value: Any, *args: Any, **kwargs: Any) -> Any:
        if isinstance(value, dict):
            value = {key: self._seal(one) for key, one in value.items()}
        return super().get_db_prep_value(value, *args, **kwargs)

    def _seal(self, value: Any) -> Any:
        if not isinstance(value, _MARKED):
            return value
        text = json.dumps(value, cls=DjangoJSONEncoder)
        return {SEALED: cipher_from_settings().seal(text, self.purpose)}

    def from_db_value(self, value: Any, *args: Any) -> Any:
        found = super().from_db_value(value, *args)
        if not isinstance(found, dict):
            return found
        return {key: self._open(one) for key, one in found.items()}

    def _open(self, value: Any) -> Any:
        if not isinstance(value, dict) or value.keys() != {SEALED}:
            return value
        text = cipher_from_settings().open(value[SEALED], self.purpose)
        return private(json.loads(text))
