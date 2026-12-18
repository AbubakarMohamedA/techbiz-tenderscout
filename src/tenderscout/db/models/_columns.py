"""Column helpers that spell the blueprint's SQL types (§7) as Django fields.

A column without NOT NULL in the SQL is optional (`null=True, blank=True`); `required=True` is
NOT NULL. `default=` becomes a database default (`db_default`), so rows written outside Django
get it too. A SQL `REFERENCES t(id)` without ON DELETE is NO ACTION (`DO_NOTHING`), and
`ON DELETE CASCADE` is done by PostgreSQL (`DB_CASCADE`), not by Django (ADR 0007).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models.functions import Now

from tenderscout.db.fields import Sha256Field, VectorField
from tenderscout.db.private import EncryptedField, PrivateJSONField

NOT_SET: Any = models.NOT_PROVIDED


class Row(models.Model):
    """Base of the blueprint tables: a readable name in the admin and in logs, no data."""

    class Meta:
        abstract = True

    def __str__(self) -> str:
        return f"{self._meta.db_table} {self.pk}"


def _opts(required: bool, default: Any, **extra: Any) -> dict[str, Any]:
    opts: dict[str, Any] = {"null": not required, "blank": not required} | extra
    if default is not NOT_SET:
        opts["db_default"] = default
    return opts


def text(*, required: bool = False, default: Any = NOT_SET, **extra: Any) -> Any:
    return models.TextField(**_opts(required, default, **extra))


def integer(*, required: bool = False, default: Any = NOT_SET) -> Any:
    return models.IntegerField(**_opts(required, default))


def smallint(*, required: bool = False) -> Any:
    return models.SmallIntegerField(**_opts(required, NOT_SET))


def bigint() -> Any:
    return models.BigIntegerField(null=True, blank=True)


def boolean(*, required: bool = False, default: Any = NOT_SET) -> Any:
    return models.BooleanField(**_opts(required, default))


def numeric(digits: int, places: int) -> Any:
    return models.DecimalField(
        max_digits=digits, decimal_places=places, null=True, blank=True
    )


def timestamptz(*, required: bool = False, now: bool = False) -> Any:
    """`timestamptz`; `now=True` is `DEFAULT now()`. Stored in UTC (§7)."""
    return models.DateTimeField(**_opts(required, Now() if now else NOT_SET))


def date() -> Any:
    return models.DateField(null=True, blank=True)


def jsonb() -> Any:
    return models.JSONField(null=True, blank=True)


def private_jsonb() -> Any:
    """`jsonb` in which single values can be sealed (`tenderscout.db.private`)."""
    return PrivateJSONField(null=True, blank=True)


def encrypted(
    column: Any, *, allowed: Sequence[str] = (), default: Any = NOT_SET
) -> Any:
    """The column sealed with the key of the bot (§16, ADR 0052): `text` in PostgreSQL. A
    `default` is set by Django, as PostgreSQL cannot seal one."""
    return EncryptedField(column, allowed, null=True, blank=True, default=default)


def text_array() -> Any:
    return ArrayField(models.TextField(), null=True, blank=True)


def bigint_array() -> Any:
    return ArrayField(models.BigIntegerField(), null=True, blank=True)


def sha256(*, required: bool = False) -> Any:
    return Sha256Field(**_opts(required, NOT_SET))


def embedding() -> Any:
    """`vector(EMBEDDING_DIM)`: 1024 for BAAI/bge-m3. Changing EMBEDDING_DIM needs a migration."""
    dim = settings.TENDERSCOUT_ENV.embeddings.dim
    return VectorField(dimensions=dim, null=True, blank=True)


def fk(
    to: str,
    *,
    cascade: bool = False,
    required: bool = False,
    db_column: str | None = None,
    related_name: str | None = None,
) -> Any:
    """`bigint REFERENCES to(id)` [ON DELETE CASCADE]."""
    return models.ForeignKey(
        to,
        on_delete=models.DB_CASCADE if cascade else models.DO_NOTHING,
        null=not required,
        blank=not required,
        db_column=db_column,
        related_name=related_name,
    )


def pk_fk(to: str, *, cascade: bool = False) -> Any:
    """`tender_id bigint PRIMARY KEY REFERENCES tender(id)`: one row per referenced row."""
    return models.OneToOneField(
        to,
        on_delete=models.DB_CASCADE if cascade else models.DO_NOTHING,
        primary_key=True,
    )
