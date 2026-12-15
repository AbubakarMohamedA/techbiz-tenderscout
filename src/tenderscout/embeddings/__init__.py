"""Local embeddings and vector search (blueprint §5.3, FR-006, ADR 0013).

`embed_texts` turns texts into vectors in batches, `embed_pending_chunks` fills `doc_chunk`
rows that have none, and `search_chunks` / `nearest` return the rows closest to a query by
pgvector's cosine distance (exact search, smallest distance first).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from django.conf import settings
from django.db.models import QuerySet

from tenderscout.db.fields import CosineDistance
from tenderscout.db.models import DocChunk
from tenderscout.embeddings import model
from tenderscout.embeddings.model import EmbeddingError

BATCH_SIZE = 32


@dataclass(frozen=True)
class ChunkHit:
    chunk: DocChunk
    distance: float  # cosine distance: 0 = same direction, 2 = opposite


def embed_texts(
    texts: Sequence[str], *, batch_size: int = BATCH_SIZE
) -> list[list[float]]:
    """One vector of EMBEDDING_DIM values per text, in order, `batch_size` texts per call."""
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1")
    if not texts:
        return []
    dim = settings.TENDERSCOUT_ENV.embeddings.dim
    embedder = model.make_embedder()
    vectors: list[list[float]] = []
    for start in range(0, len(texts), batch_size):
        batch = list(texts[start : start + batch_size])
        got = embedder.encode(batch)
        if len(got) != len(batch):
            raise EmbeddingError(
                f"model gave {len(got)} vectors for {len(batch)} texts"
            )
        for vector in got:
            if len(vector) != dim:
                raise EmbeddingError(
                    f"model gave {len(vector)} values, but EMBEDDING_DIM is {dim}"
                )
        vectors.extend(got)
    return vectors


def embed_pending_chunks(
    *, document_ids: Iterable[int] | None = None, batch_size: int = BATCH_SIZE
) -> int:
    """Embed every chunk without a vector (of these documents only, if given); return how many."""
    pending = DocChunk.objects.filter(embedding__isnull=True).order_by("id")
    if document_ids is not None:
        pending = pending.filter(document_id__in=list(document_ids))
    done = 0
    while batch := list(pending[:batch_size]):
        vectors = embed_texts([c.text or "" for c in batch], batch_size=batch_size)
        for chunk, vector in zip(batch, vectors, strict=True):
            chunk.embedding = vector
        DocChunk.objects.bulk_update(batch, ["embedding"])
        done += len(batch)
    return done


def nearest[M: Any](
    queryset: QuerySet[M], vector: Sequence[float], *, limit: int
) -> list[M]:
    """The `limit` rows of `queryset` whose `embedding` is closest to `vector`; each has
    `.distance`. Rows without an embedding are left out."""
    if limit < 1:
        raise ValueError("limit must be at least 1")
    return list(
        queryset.filter(embedding__isnull=False)
        .annotate(distance=CosineDistance("embedding", vector))
        .order_by("distance", "pk")[:limit]
    )


def search_chunks(
    query: str, *, limit: int = 5, tender_id: int | None = None
) -> list[ChunkHit]:
    """The document chunks closest in meaning to `query`, of one tender if given."""
    chunks = DocChunk.objects.select_related("document")
    if tender_id is not None:
        chunks = chunks.filter(document__tender_id=tender_id)
    [vector] = embed_texts([query])
    return [ChunkHit(c, _distance(c)) for c in nearest(chunks, vector, limit=limit)]


def _distance(row: Any) -> float:
    """The `distance` that `nearest` annotated (type checkers cannot see annotations)."""
    return float(row.distance)


__all__ = [
    "BATCH_SIZE",
    "ChunkHit",
    "EmbeddingError",
    "embed_pending_chunks",
    "embed_texts",
    "model",
    "nearest",
    "search_chunks",
]
