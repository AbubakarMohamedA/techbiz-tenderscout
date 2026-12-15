"""The real model wrapper, on a stand-in `sentence_transformers` module: the tests never load
torch or the model. It must load from local files only, on the CPU, and match EMBEDDING_DIM."""

from __future__ import annotations

import sys
import types
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any

import pytest
from django.conf import settings

from tenderscout.embeddings import EmbeddingError, model

pytestmark = pytest.mark.fr("FR-006")

DIM = settings.TENDERSCOUT_ENV.embeddings.dim
NAME = settings.TENDERSCOUT_ENV.embeddings.model
# Taken at import, before the fake_embedder fixture replaces it.
REAL_MAKE_EMBEDDER = model.make_embedder


@dataclass
class Stub:
    """What the stand-in SentenceTransformer class saw and will answer."""

    dim: int = DIM
    missing: bool = False
    loads: list[dict[str, Any]] = field(default_factory=list)
    encodes: list[dict[str, Any]] = field(default_factory=list)


@pytest.fixture
def stub(monkeypatch: pytest.MonkeyPatch) -> Iterator[Stub]:
    state = Stub()

    class SentenceTransformer:
        def __init__(self, name: str, **kwargs: Any) -> None:
            state.loads.append({"name": name, **kwargs})
            if state.missing:
                raise OSError("We couldn't connect to 'https://huggingface.co'")

        def get_embedding_dimension(self) -> int:
            return state.dim

        def encode(self, texts: Sequence[str], **kwargs: Any) -> list[list[float]]:
            state.encodes.append({"texts": list(texts), **kwargs})
            return [[1.0] + [0.0] * (state.dim - 1) for _ in texts]

    module = types.ModuleType("sentence_transformers")
    module.SentenceTransformer = SentenceTransformer  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)
    model.local_model.cache_clear()
    yield state
    model.local_model.cache_clear()


def test_the_model_loads_from_local_files_only_on_the_cpu(stub: Stub) -> None:
    model.local_model(NAME, DIM)
    assert stub.loads == [{"name": NAME, "device": "cpu", "local_files_only": True}]


def test_the_bot_uses_the_configured_model(stub: Stub) -> None:
    embedder = REAL_MAKE_EMBEDDER()
    assert isinstance(embedder, model.LocalModel)
    assert embedder is model.local_model(NAME, DIM)
    assert [load["name"] for load in stub.loads] == [NAME]


def test_the_model_is_loaded_once_per_process(stub: Stub) -> None:
    assert model.local_model(NAME, DIM) is model.local_model(NAME, DIM)
    assert len(stub.loads) == 1


def test_a_model_that_is_not_downloaded_gives_a_clear_error(stub: Stub) -> None:
    stub.missing = True
    with pytest.raises(EmbeddingError, match=f"hf download {NAME}"):
        model.local_model(NAME, DIM)


def test_a_model_of_another_dimension_than_embedding_dim_is_refused(
    stub: Stub,
) -> None:
    stub.dim = DIM // 2
    with pytest.raises(EmbeddingError, match=f"gives {DIM // 2} values"):
        model.local_model(NAME, DIM)


def test_vectors_are_normalised_floats_in_the_given_batch_size(stub: Stub) -> None:
    vectors = model.local_model(NAME, DIM).encode(["a", "b"], batch_size=8)
    assert vectors == [[1.0] + [0.0] * (DIM - 1)] * 2
    assert all(type(v) is float for v in vectors[0])
    [call] = stub.encodes
    assert call["normalize_embeddings"] is True
    assert call["batch_size"] == 8
    assert call["show_progress_bar"] is False
