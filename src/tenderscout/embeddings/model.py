"""The local embedding model (blueprint §5.3, ADR 0013): `EMBEDDING_MODEL` run with
sentence-transformers on the CPU, from local files only. The bot never downloads it; the operator
does, once (`hf download <EMBEDDING_MODEL>`).

sentence-transformers (and with it torch) is imported on first use only, so processes that never
embed stay small. Callers go through `make_embedder()`, which the tests replace with a fake.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import cache
from typing import Any, Protocol

from django.conf import settings


class EmbeddingError(RuntimeError):
    """The model is missing, or does not give EMBEDDING_DIM values per text."""


class Embedder(Protocol):
    def encode(self, texts: Sequence[str]) -> list[list[float]]: ...


class LocalModel:
    """One loaded sentence-transformers model. Vectors are normalised to length 1."""

    def __init__(self, name: str, dim: int) -> None:
        # Imported here, on first use: it loads torch.
        from sentence_transformers import SentenceTransformer

        try:
            self._model: Any = SentenceTransformer(
                name, device="cpu", local_files_only=True
            )
        except OSError as error:
            raise EmbeddingError(
                f"Embedding model {name} is not on this machine; download it once with "
                f"`hf download {name}` (into HF_HOME)"
            ) from error
        size = self._model.get_embedding_dimension()
        if size != dim:
            raise EmbeddingError(
                f"Embedding model {name} gives {size} values, but EMBEDDING_DIM is {dim}"
            )

    def encode(
        self, texts: Sequence[str], *, batch_size: int = 32
    ) -> list[list[float]]:
        vectors = self._model.encode(
            list(texts),
            batch_size=batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return [[float(v) for v in row] for row in vectors]


@cache
def local_model(name: str, dim: int) -> LocalModel:
    """Loaded once per process: bge-m3 takes seconds and about 2 GB of memory to load."""
    return LocalModel(name, dim)


def make_embedder() -> Embedder:
    config = settings.TENDERSCOUT_ENV.embeddings
    return local_model(config.model, config.dim)
