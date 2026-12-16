"""pgvector similarity search over doc_chunk (blueprint §5.3), on a fixture corpus."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tenderscout.embeddings import embed_pending_chunks, nearest, search_chunks
from tests.db.factories import SHA_B, make_document, make_tender, model
from tests.embeddings.fake_embedder import FakeEmbedder

pytestmark = [pytest.mark.fr("FR-006"), pytest.mark.django_db]

CORPUS = json.loads(
    (Path(__file__).parents[1] / "fixtures/embeddings/corpus.json").read_text()
)


def _load_corpus(document: Any) -> None:
    for chunk in CORPUS["chunks"]:
        model("DocChunk").objects.create(document=document, **chunk)


@pytest.fixture
def document() -> Any:
    document = make_document(make_tender())
    _load_corpus(document)
    embed_pending_chunks()
    return document


@pytest.mark.parametrize(
    "case", CORPUS["queries"], ids=[q["section"] for q in CORPUS["queries"]]
)
def test_search_returns_the_closest_chunk_for_a_known_query(
    document: Any, case: dict[str, str]
) -> None:
    hits = search_chunks(case["query"], limit=3)
    assert hits[0].chunk.section == case["section"]
    assert [h.distance for h in hits] == sorted(h.distance for h in hits)


def test_identical_text_is_at_distance_zero(document: Any) -> None:
    text = CORPUS["chunks"][1]["text"]
    hit = search_chunks(text, limit=1)[0]
    assert hit.chunk.text == text
    assert hit.distance == pytest.approx(0.0, abs=1e-5)


def test_limit_caps_the_number_of_hits(document: Any) -> None:
    assert len(search_chunks("tender", limit=2)) == 2


def test_search_can_be_kept_to_one_tender(document: Any) -> None:
    other = make_document(make_tender(title="Other tender"), sha256=SHA_B)
    _load_corpus(other)
    embed_pending_chunks()
    hits = search_chunks("bank guarantee", limit=20, tender_id=other.tender_id)
    assert len(hits) == len(CORPUS["chunks"])
    assert {h.chunk.document_id for h in hits} == {other.pk}


def test_chunks_without_an_embedding_are_not_returned(document: Any) -> None:
    model("DocChunk").objects.create(document=document, text="bank guarantee")
    hits = search_chunks("bank guarantee", limit=20)
    assert all(h.chunk.embedding is not None for h in hits)
    assert len(hits) == len(CORPUS["chunks"])


def test_pending_chunks_are_embedded_in_batches(fake_embedder: FakeEmbedder) -> None:
    document = make_document(make_tender())
    _load_corpus(document)
    model("DocChunk").objects.create(document=document, text=None)
    done = embed_pending_chunks(batch_size=4)
    assert done == len(CORPUS["chunks"]) + 1
    assert [len(b) for b in fake_embedder.batches] == [4, 3]
    assert not model("DocChunk").objects.filter(embedding__isnull=True).exists()
    assert embed_pending_chunks() == 0


def test_pending_chunks_can_be_kept_to_some_documents() -> None:
    first = make_document(make_tender())
    second = make_document(make_tender(), sha256=SHA_B)
    _load_corpus(first)
    _load_corpus(second)
    assert embed_pending_chunks(document_ids=[second.pk]) == len(CORPUS["chunks"])
    pending = model("DocChunk").objects.filter(embedding__isnull=True)
    assert {c.document_id for c in pending} == {first.pk}


def test_nearest_works_on_any_embedding_column(fake_embedder: FakeEmbedder) -> None:
    capability = model("Capability")
    for name in ["QR-code document verification", "M-Pesa Daraja payments"]:
        capability.objects.create(name=name, embedding=fake_embedder.vector(name))
    rows = nearest(capability.objects.all(), fake_embedder.vector("Daraja"), limit=1)
    assert [r.name for r in rows] == ["M-Pesa Daraja payments"]
    assert rows[0].distance < 1.0


def test_a_limit_below_one_is_refused(document: Any) -> None:
    with pytest.raises(ValueError, match="limit"):
        search_chunks("tender", limit=0)
