"""pgvector is installed by the migrations, and the embedding columns take vectors of the
configured size (EMBEDDING_DIM, Appendix B) and refuse any other size."""

from __future__ import annotations

from typing import Any

import pytest
from django.conf import settings
from django.db import DataError, connection, transaction

from tests.db.factories import make_document, make_tender, model

pytestmark = [pytest.mark.fr("FR-002"), pytest.mark.django_db]

DIM = settings.TENDERSCOUT_ENV.embeddings.dim
EMBEDDING_COLUMNS = [
    ("doc_chunk", "embedding"),
    ("portfolio_project", "embedding"),
    ("portfolio_asset", "embedding"),
    ("capability", "embedding"),
]


def test_pgvector_extension_is_present() -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
        row = cursor.fetchone()
    assert row is not None, "the vector extension is not installed"


@pytest.mark.parametrize(("table", "column"), EMBEDDING_COLUMNS)
def test_embedding_columns_have_the_configured_dimension(
    table: str, column: str
) -> None:
    with connection.cursor() as cursor:
        cursor.execute(
            """SELECT format_type(a.atttypid, a.atttypmod) FROM pg_attribute a
               JOIN pg_class c ON c.oid = a.attrelid
               WHERE c.relname = %s AND a.attname = %s""",
            [table, column],
        )
        assert cursor.fetchone() == (f"vector({DIM})",)


def _chunk(embedding: list[float] | None) -> Any:
    return model("DocChunk").objects.create(
        document=make_document(make_tender()), text="Section 1", embedding=embedding
    )


def test_a_vector_of_the_configured_dimension_round_trips() -> None:
    vector = [i / DIM for i in range(DIM)]
    chunk = _chunk(vector)
    stored = model("DocChunk").objects.get(pk=chunk.pk).embedding
    assert stored == pytest.approx(vector, abs=1e-6)  # pgvector stores float4


def test_a_vector_of_another_dimension_is_refused() -> None:
    with pytest.raises(DataError), transaction.atomic():
        _chunk([0.5] * (DIM - 1))


def test_an_embedding_may_be_missing() -> None:
    chunk = _chunk(None)
    assert model("DocChunk").objects.get(pk=chunk.pk).embedding is None


def test_cosine_distance_works_on_stored_vectors() -> None:
    _chunk([1.0] + [0.0] * (DIM - 1))
    probe = "[" + ",".join(["1"] + ["0"] * (DIM - 1)) + "]"
    with connection.cursor() as cursor:
        cursor.execute("SELECT embedding <=> %s::vector FROM doc_chunk", [probe])
        assert cursor.fetchone() == (pytest.approx(0.0),)
