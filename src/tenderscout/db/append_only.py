"""Append-only tables: rows are added and read, never changed or removed, through Django (§16).

This guards against our own code. A person with the database password can still change rows, and
the code's underscore methods (`_base_manager`, `_raw_delete`) are not covered (ADR 0010).
"""

from __future__ import annotations

from collections.abc import Collection, Iterable
from typing import Any, NoReturn, override

from django.db import models


class AppendOnlyError(RuntimeError):
    """Something tried to change or delete a row of an append-only table."""


def _refuse(model: type[models.Model], what: str) -> NoReturn:
    raise AppendOnlyError(f"{model._meta.db_table} is append-only: {what} is refused")


class AppendOnlyQuerySet[M: models.Model](models.QuerySet[M]):
    """Refuses update() and delete(), and so bulk_update() and the async forms, which use
    them. update_or_create() is refused by the model's save()."""

    def update(self, **kwargs: Any) -> NoReturn:
        _refuse(self.model, "update")

    def delete(self) -> NoReturn:
        _refuse(self.model, "delete")

    @override
    def bulk_create(
        self,
        objs: Iterable[M],
        batch_size: int | None = None,
        ignore_conflicts: bool = False,
        update_conflicts: bool = False,
        update_fields: Collection[str] | None = None,
        unique_fields: Collection[str] | None = None,
    ) -> list[M]:
        if update_conflicts:
            _refuse(self.model, "update")
        return super().bulk_create(objs, batch_size, ignore_conflicts)


class AppendOnly(models.Model):
    """Base of an append-only model."""

    objects = AppendOnlyQuerySet.as_manager()

    class Meta:
        abstract = True

    def save(self, *, force_update: bool = False, **kwargs: Any) -> None:
        if force_update or not self._state.adding:
            _refuse(type(self), "update")
        # Always an INSERT: an object given an existing id must not overwrite that row.
        super().save(**(kwargs | {"force_insert": True}))

    def delete(self, *args: Any, **kwargs: Any) -> NoReturn:
        _refuse(type(self), "delete")
