"""Batch embedding (blueprint §5.3): vectors of EMBEDDING_DIM values, in batches, without network."""

from __future__ import annotations

import socket
from typing import Any, NoReturn

import pytest
from django.conf import settings

from tenderscout.embeddings import EmbeddingError, embed_texts, model
from tests.embeddings.fake_embedder import FakeEmbedder

pytestmark = pytest.mark.fr("FR-006")

DIM = settings.TENDERSCOUT_ENV.embeddings.dim


def test_embedding_dimension_matches_embedding_dim() -> None:
    vectors = embed_texts(["Supply of a revenue system", "Tender security"])
    assert len(vectors) == 2
    assert all(len(v) == DIM for v in vectors)


def test_a_model_of_another_dimension_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(model, "make_embedder", lambda: FakeEmbedder(dim=DIM - 1))
    with pytest.raises(EmbeddingError, match=f"EMBEDDING_DIM is {DIM}"):
        embed_texts(["Supply of a revenue system"])


def test_a_model_that_returns_the_wrong_number_of_vectors_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Short(FakeEmbedder):
        def encode(self, texts: Any) -> list[list[float]]:
            return super().encode(texts)[:-1]

    monkeypatch.setattr(model, "make_embedder", lambda: Short(dim=DIM))
    with pytest.raises(EmbeddingError, match="1 vectors for 2 texts"):
        embed_texts(["one", "two"])


def test_texts_are_embedded_in_batches(fake_embedder: FakeEmbedder) -> None:
    texts = [f"chunk {i}" for i in range(5)]
    vectors = embed_texts(texts, batch_size=2)
    assert [len(b) for b in fake_embedder.batches] == [2, 2, 1]
    assert vectors == [fake_embedder.vector(t) for t in texts]


def test_no_texts_means_no_model_call(fake_embedder: FakeEmbedder) -> None:
    assert embed_texts([]) == []
    assert fake_embedder.batches == []


def test_batch_size_must_be_positive() -> None:
    with pytest.raises(ValueError, match="batch_size"):
        embed_texts(["x"], batch_size=0)


def test_embedding_runs_offline_no_network_in_tests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def no_network(*args: object, **kwargs: object) -> NoReturn:
        raise AssertionError("embedding tried to use the network")

    monkeypatch.setattr(socket, "create_connection", no_network)
    monkeypatch.setattr(socket, "getaddrinfo", no_network)
    monkeypatch.setattr(socket.socket, "connect", no_network)

    vectors = embed_texts(["Tender security of KES 200,000"])
    assert len(vectors[0]) == DIM


def test_tests_never_get_the_real_model(fake_embedder: FakeEmbedder) -> None:
    assert model.make_embedder() is fake_embedder
