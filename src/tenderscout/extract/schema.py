"""The form of Claude's answer (§10.4): requirements with the place they were read."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

type Stage = Literal["MANDATORY", "TECHNICAL", "FINANCIAL", "POST_QUALIFICATION"]


class ExtractedItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stage: Stage
    code: str  # the tender's own numbering, "" when it has none
    requirement_type: str
    text: str = Field(min_length=1)
    normalised: dict[str, Any]
    is_pass_fail: bool | None
    max_score: float | None
    lot_no: str  # "ALL" or the lot's number
    chunk: int  # id of the chunk the snippet is copied from
    page: int  # PDF page of the snippet, within the chunk's pages
    snippet: str = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)


class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    requirements: list[ExtractedItem]
