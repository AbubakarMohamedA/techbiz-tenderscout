"""The chunks that go to Claude (§10.1, §10.2 step 1): section titles, words that state
requirements, and vector search. Documents replaced by a newer version are not read. A file a
person reviewed as a template (FR-071) is not sent: what the person approved is used instead.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any

from common.logging import log_event
from tenderscout.db.models import DocChunk, Document
from tenderscout.documents.templates import reviewed_result
from tenderscout.embeddings import EmbeddingError, search_chunks

logger = logging.getLogger("tenderscout.extract")

# Where requirements live (§10.1). Matched against the section title.
_REQUIREMENT_SECTIONS = re.compile(
    r"evaluation|qualification|mandatory|preliminary|data\s*sheet|instructions\s+to"
    r"|terms\s+of\s+reference|schedule\s+of\s+requirements|specification|price\s+schedule"
    r"|form\s+of\s+tender|tender(?:ing)?\s+forms|bidding\s+forms|eligib|due\s+diligence"
    r"|proposal|criteria|declaration",
    re.IGNORECASE,
)
# Words with which a text states a requirement.
_SIGNALS = re.compile(
    r"\b(?:shall|must|mandatory|required|requirements?|eligib\w*|submit\w*|attach\w*"
    r"|provide|certificate|declaration|security|validity|experience|turnover|marks?|score"
    r"|criteri\w*|licen[cs]e|registration|compliance)\b",
    re.IGNORECASE,
)
# The sections the missed-items pass goes through (§10.2 step 5).
_EVALUATION = re.compile(
    r"evaluation|qualification|mandatory|preliminary|data\s*sheet|criteria",
    re.IGNORECASE,
)
# Terms of Reference and scope: what the tenderer must have or provide is stated there too, and
# was missed (ADR 0023 §15). Always read, by both passes. Matched against the section title.
_SCOPE = re.compile(
    r"terms\s+of\s+reference|scope\s+of\s+(?:the\s+)?(?:work|services|assignment|supply)"
    r"|requirements\s+of\s+the\s+(?:consultant|contractor|supplier|service\s+provider"
    r"|bidder|tenderer|firm)|(?:schedule|statement)\s+of\s+requirements"
    r"|technical\s+specifications?",
    re.IGNORECASE,
)
# A whole document is one when its title says so: a TOR file's own headings rarely do.
_TOR = re.compile(r"(?<![A-Za-z])TOR(?![A-Za-z])")  # in capitals, as a word of its own
QUERIES = (
    "mandatory requirements",
    "evaluation criteria",
    "technical specifications",
    "price schedule",
)
VECTOR_HITS = 8


@dataclass(frozen=True)
class Reviewed:
    document_id: int
    requirements: list[dict[str, Any]]


@dataclass
class Gathered:
    chunks: list[int] = field(
        default_factory=list
    )  # for the extraction, in reading order
    evaluation: list[int] = field(default_factory=list)  # for the missed-items pass
    reviewed: list[Reviewed] = field(default_factory=list)


def gather(tender_id: int) -> Gathered:
    current = Document.objects.filter(tender_id=tender_id, superseded_by=None)
    result = Gathered()
    readable: list[int] = []
    scope_documents: set[int] = set()
    for document in current.select_related("template").order_by("id"):
        approved = reviewed_result(document)
        if approved is not None:
            result.reviewed.append(
                Reviewed(document.pk, list(approved.get("requirements", [])))
            )
            continue
        readable.append(document.pk)
        if is_scope_document(document.title or ""):
            scope_documents.add(document.pk)
    rows = DocChunk.objects.filter(document_id__in=readable).order_by(
        "document_id", "page_from", "id"
    )
    found = _vector_hits(tender_id, readable)
    for chunk_id, document_id, section, text in rows.values_list(
        "id", "document_id", "section", "text"
    ):
        title, body = section or "", text or ""
        scope = document_id in scope_documents or bool(_SCOPE.search(title))
        if scope or _REQUIREMENT_SECTIONS.search(title) or _SIGNALS.search(body):
            found.add(chunk_id)
        if chunk_id in found:
            result.chunks.append(chunk_id)
            if scope or _EVALUATION.search(title):
                result.evaluation.append(chunk_id)
    return result


def is_scope_document(title: str) -> bool:
    """A Terms of Reference, scope of work or specification file, by its title."""
    words = re.sub(r"[_\-.]+", " ", title)  # file names join their words
    return bool(_SCOPE.search(words) or _TOR.search(words))


def _vector_hits(tender_id: int, documents: list[int]) -> set[int]:
    """The chunks closest in meaning to the queries. Only when the chunks were embedded."""
    chunks = DocChunk.objects.filter(document_id__in=documents)
    if not chunks.filter(embedding__isnull=False).exists():
        return set()
    try:
        return {
            hit.chunk.pk
            for query in QUERIES
            for hit in search_chunks(query, limit=VECTOR_HITS, tender_id=tender_id)
            if hit.chunk.document_id in documents
        }
    except EmbeddingError as error:  # the words still find what they find
        log_event(logger, "extract.no_vector_search", level=logging.WARNING, exc=error)
        return set()
