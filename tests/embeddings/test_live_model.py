"""The real embedding model (`make live`, never in CI). Download it once first, for example
`.venv/bin/hf download BAAI/bge-m3` (about 2.3 GB); the bot itself never downloads it."""

from __future__ import annotations

import math

import pytest
from django.conf import settings

from tenderscout.embeddings import embed_texts

pytestmark = [pytest.mark.fr("FR-006"), pytest.mark.live]


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True)) / (
        math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    )


def test_the_real_model_gives_embedding_dim_values_and_ranks_by_meaning() -> None:
    query, near, far = embed_texts(
        [
            "Is a bid bond required?",
            "A tender security in the form of a bank guarantee is required.",
            "Training of county staff on system administration.",
        ]
    )
    assert len(query) == settings.TENDERSCOUT_ENV.embeddings.dim
    assert _cosine(query, near) > _cosine(query, far)
