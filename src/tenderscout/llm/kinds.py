"""Task kinds: how to build the prompt of a task from what its row refers to (§5.4.1).

`llm_task` holds ids and small parameters, never document text, so a task can be rebuilt after a
restart. The FR that needs a kind registers it once, at import:

    register(TaskKind(name="CLASSIFY", model="classify", system=..., instruction=..., schema=...))
"""

from __future__ import annotations

import html
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from django.conf import settings
from pydantic import BaseModel

from tenderscout.db.models import DocChunk
from tenderscout.llm.client import full_system
from tenderscout.llm.errors import LlmError


@dataclass(frozen=True)
class Chunk:
    id: int
    text: str
    label: str = ""  # where it comes from, for the citation: document, pages, section
    section: str | None = None


def document_chunks(ids: Iterable[int]) -> dict[int, Chunk]:
    """Chunks of tender documents (`doc_chunk`) by id; unknown ids are left out."""
    return {row.pk: _chunk(row) for row in DocChunk.objects.filter(pk__in=list(ids))}


def _chunk(row: DocChunk) -> Chunk:
    pages = f"pages {row.page_from}-{row.page_to}" if row.page_from else ""
    parts = [f"document {row.document_id}", pages, row.section or ""]
    return Chunk(row.pk, row.text or "", ", ".join(filter(None, parts)), row.section)


@dataclass(frozen=True)
class TaskKind:
    name: str  # llm_task.kind: CLASSIFY, EXTRACT, MISSED_ITEMS, METHOD, ...
    model: Literal["classify", "extract", "draft", "qa"]  # which LLM_MODEL_* setting
    system: (
        str  # the same for passes that read the same documents, so the cache is used
    )
    instruction: Callable[[Mapping[str, Any]], str]  # the question, from the parameters
    schema: type[BaseModel] | None = None  # None: the answer is text
    load: Callable[[Iterable[int]], dict[int, Chunk]] = document_chunks

    @property
    def model_id(self) -> str:
        return str(getattr(settings.TENDERSCOUT_ENV.llm, f"model_{self.model}"))

    @property
    def full_system(self) -> str:
        return full_system(self.system, self.schema)


KINDS: dict[str, TaskKind] = {}


def register(kind: TaskKind) -> TaskKind:
    if kind.name in KINDS:
        raise ValueError(f"task kind {kind.name} is registered twice")
    KINDS[kind.name] = kind
    return kind


def get_kind(name: str | None) -> TaskKind:
    if name not in KINDS:
        raise LlmError(f"unknown task kind {name}")
    return KINDS[name]


@dataclass(frozen=True)
class Piece:
    """A chunk, or the part of it between two character positions."""

    chunk: Chunk
    start: int = 0
    end: int | None = None

    @property
    def ref(self) -> dict[str, int]:
        ref = {"id": self.chunk.id}
        if self.end is not None:
            ref |= {"start": self.start, "end": self.end}
        return ref

    def render(self) -> str:
        source = html.escape(self.chunk.label)
        # Text of a document must not be able to end its own tags.
        text = self.chunk.text[self.start : self.end]
        for tag in ("chunk", "documents"):
            text = text.replace(f"</{tag}", f"&lt;/{tag}")
        return f'<chunk id="{self.chunk.id}" source="{source}">\n{text}\n</chunk>'


def load_pieces(kind: TaskKind, refs: Sequence[Mapping[str, int]]) -> list[Piece]:
    """The pieces a row refers to, in its order, with their text as it is now."""
    chunks = kind.load({ref["id"] for ref in refs}) if refs else {}
    missing = sorted({ref["id"] for ref in refs} - set(chunks))
    if missing:
        raise LlmError(f"no such chunk: {', '.join(map(str, missing))}")
    return [Piece(chunks[r["id"]], r.get("start", 0), r.get("end")) for r in refs]


def build_user(
    kind: TaskKind, pieces: Sequence[Piece], params: Mapping[str, Any]
) -> str:
    """The documents first and the question last: later passes re-use the cached documents."""
    question = kind.instruction(params)
    if not pieces:
        return question
    documents = "\n".join(piece.render() for piece in pieces)
    return f"<documents>\n{documents}\n</documents>\n\n{question}"
