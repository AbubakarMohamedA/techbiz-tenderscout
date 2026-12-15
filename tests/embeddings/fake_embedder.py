"""A small deterministic stand-in for the embedding model (README §4.4: no live services, and
the real model is far too large for the test machine).

Each word is hashed to one position and sign of the vector, and the sum is scaled to length 1:
texts that share words are close, texts that share none are about orthogonal. No network, no
files, no torch.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass, field

WORD = re.compile(r"[a-z0-9]+")
STOPWORDS = frozenset(
    "a an and are as at be by for from in is it of on or shall the to with which".split()
)


@dataclass
class FakeEmbedder:
    """Answers like `tenderscout.embeddings.model.Embedder`; `batches` records every call."""

    dim: int
    batches: list[list[str]] = field(default_factory=list)

    def encode(self, texts: Sequence[str]) -> list[list[float]]:
        self.batches.append(list(texts))
        return [self.vector(text) for text in texts]

    def vector(self, text: str) -> list[float]:
        words = [w for w in WORD.findall(text.lower()) if w not in STOPWORDS]
        values = [0.0] * self.dim
        for word in words or ["<empty>"]:
            digest = hashlib.blake2b(word.encode(), digest_size=8).digest()
            position = int.from_bytes(digest[:4]) % self.dim
            values[position] += 1.0 if digest[4] & 1 else -1.0
        norm = math.sqrt(sum(v * v for v in values)) or 1.0
        return [v / norm for v in values]
