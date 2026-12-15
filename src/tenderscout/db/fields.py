"""Column types of blueprint §7 that Django has no field for: `char(64)` hashes and pgvector's
`vector(n)` (ADR 0007), and pgvector's cosine distance for search (ADR 0013)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from django.db import models
from django.db.backends.base.base import BaseDatabaseWrapper
from django.db.models.expressions import Expression, Func, Value
from django.db.models.functions import Cast

if TYPE_CHECKING:  # Django's Field is generic for type checkers only
    _TextBase = models.Field[str, str]
    _VectorBase = models.Field[Sequence[float] | None, list[float] | None]
else:
    _TextBase = _VectorBase = models.Field


class Sha256Field(_TextBase):
    """`char(64)`: a hex SHA-256 digest."""

    description = "SHA-256 hex digest, char(64)"

    def db_type(self, connection: BaseDatabaseWrapper) -> str:
        return "char(64)"


class VectorField(_VectorBase):
    """pgvector's `vector(dimensions)`, read and written as a list of floats."""

    description = "pgvector vector of fixed dimension"

    def __init__(self, *args: Any, dimensions: int, **kwargs: Any) -> None:
        self.dimensions = dimensions
        super().__init__(*args, **kwargs)

    def deconstruct(self) -> Any:
        name, path, args, kwargs = super().deconstruct()
        kwargs["dimensions"] = self.dimensions
        return name, path, args, kwargs

    def db_type(self, connection: BaseDatabaseWrapper) -> str:
        return f"vector({self.dimensions})"

    def get_prep_value(self, value: Any) -> str | None:
        if value is None:
            return None
        return "[" + ",".join(repr(float(v)) for v in value) + "]"

    def from_db_value(
        self, value: str | None, expression: Expression, connection: BaseDatabaseWrapper
    ) -> list[float] | None:
        if value is None:
            return None
        return [float(v) for v in value.strip("[]").split(",")]


class CosineDistance(Func):
    """pgvector's `column <=> query::vector(n)`: 0 for the same direction, 2 for the opposite.
    The query vector is a bound parameter, cast to the column's type."""

    arg_joiner = " <=> "
    template = "(%(expressions)s)"
    output_field = models.FloatField()

    def __init__(self, column: str, vector: Sequence[float]) -> None:
        field = VectorField(dimensions=len(vector))
        query = Cast(Value(field.get_prep_value(vector)), output_field=field)
        super().__init__(models.F(column), query)
