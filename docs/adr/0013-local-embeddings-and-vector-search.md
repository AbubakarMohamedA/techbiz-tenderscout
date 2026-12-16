# ADR 0013: Local embeddings and vector search

- Status: Accepted
- Date: 2026-12-15 (FR-006)

## Context

Blueprint §5.3 asks for a local open-source embedding model (e.g. `BAAI/bge-m3`, 1024 values)
run with `sentence-transformers` on the VM, with the vectors stored in pgvector. FR-002 created the
`vector(EMBEDDING_DIM)` columns. The blueprint does not say how torch is installed, how the model gets
onto the VM, which distance to use, or whether to index the vectors. The build machine (7 GB RAM,
shared) cannot hold the 2.3 GB model, and the tests must not use the network.

## Decision

1. **CPU-only torch.** The VM has no GPU, and torch from PyPI pulls several GB of CUDA libraries.
   `pyproject.toml` takes torch from PyTorch's CPU index (`[tool.uv.sources]`, `explicit = true`,
   so every other package stays on PyPI). `tools/lock.sh` writes that index as an
   `--extra-index-url` line at the top of both lockfiles. The `+cpu` pin and the sha256 hashes still
   decide which files pip accepts.
2. **No download at run time.** `LocalModel` loads with `local_files_only=True` on the CPU. A model
   that is not on disk is an `EmbeddingError` that names the command to fetch it
   (`hf download <EMBEDDING_MODEL>`, run once by the operator, into `HF_HOME`). A model whose size
   differs from `EMBEDDING_DIM` is refused at load. The model loads once per process, on first use,
   and `sentence_transformers` (with torch) is imported only then. Web and crawl processes never load it.
3. **Cosine distance on normalised vectors.** bge-m3 is trained for cosine similarity. Vectors are
   normalised by the model, and search orders by pgvector's `<=>` (`CosineDistance` in
   `db/fields.py`), smallest first, with ties broken by id.
4. **Exact search, no ANN index yet.** The corpus is a few hundred tenders' chunks. An exact scan
   is fast enough at that size, needs no migration and never misses a neighbour. Add an HNSW index
   (`vector_cosine_ops`) when `doc_chunk` passes about 100,000 embedded rows.
5. **One entry point.** Features call `embed_texts`, `embed_pending_chunks`, `search_chunks` or
   `nearest` (any model with an `embedding` column, e.g. `capability` for FR-051) in
   `tenderscout.embeddings`. These calls go through `model.make_embedder()`. The batch size is 32,
   which keeps bge-m3's memory on the CPU modest.
6. **Tests use a fake.** An autouse fixture (`fake_embedder`) puts a deterministic hashed
   bag-of-words embedder in place of the model for every test not marked `live`. The real-model
   test is `tests/embeddings/test_live_model.py` (`make live`, after the download).

## Consequences

- Every install, including CI and the release image, reaches `download.pytorch.org` for torch.
- pip-audit cannot look up `+cpu` versions on PyPI. `tools/audit-deps.sh`, used by `tools/verify.sh`
  and CI, audits copies of the lockfiles with the label removed, because advisories are filed
  against the upstream version.
  The release image grows by about 1 GB (CPU torch, transformers, scipy, scikit-learn).
- The VM needs the model in `HF_HOME` before the first document is processed. The operator
  downloads it once, at deploy time.
- Changing `EMBEDDING_MODEL` to a model of another size needs a migration of every `vector` column
  and a full re-embed.
- The fake's similarity reflects shared words only, so search-quality judgements need the real
  model (`make live`, or the quality set of later FRs).
