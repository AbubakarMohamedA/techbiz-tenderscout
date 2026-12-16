"""What the bot answered for a tender: recorded answers, or a live run asked for by flag.

A recording is `<folder>/<TID>.json` in the shape of blueprint §10.4 with the citation fields of
FR-020 (`source_document`, `source_page`, `source_snippet`, and `source_sheet` for spreadsheets),
plus the method code and the software label:

    {"tid": "T15", "method_code": "RFQ", "is_software": false, "requirements": [{...}]}

A source that does not give a method or a label (the extractor alone, FR-020) records null: the
check counts it as a wrong answer.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from common.app_config_models import METHOD_CODES
from tenderscout.evaluation.model import ALL_LOTS, Citation, Requirement
from tenderscout.evaluation.normalise import canonical_type


class AnswerError(Exception):
    """There is no usable answer, or no way to get one."""


class NoAnswerError(AnswerError):
    """Nothing was recorded for this tender."""


@dataclass(frozen=True)
class Answer:
    tid: str
    method_code: str | None  # None: this source does not say
    is_software: bool | None
    requirements: tuple[Requirement, ...]


class AnswerSource(Protocol):
    def answer(self, tid: str) -> Answer: ...


class _Item(BaseModel):
    model_config = ConfigDict(extra="ignore")

    stage: Literal["MANDATORY", "TECHNICAL", "FINANCIAL", "POST_QUALIFICATION"]
    code: str = ""
    requirement_type: str
    text: str
    normalised: dict[str, Any] = Field(default_factory=dict)
    lot_no: str = ALL_LOTS
    source_document: str | None = None
    source_page: int | None = None
    source_sheet: str | None = None
    source_snippet: str | None = None
    computed: list[str] = Field(default_factory=list)

    def citation(self) -> Citation | None:
        """None when a person could not look it up: no document, words, page or sheet."""
        if not self.source_document or not self.source_snippet:
            return None
        if self.source_page is None and not self.source_sheet:
            return None
        return Citation(
            self.source_document,
            self.source_page,
            self.source_snippet,
            self.source_sheet,
        )

    def requirement(self) -> Requirement:
        name, label = canonical_type(self.stage, self.requirement_type, self.normalised)
        return Requirement(
            stage=self.stage,
            code=self.code,
            requirement_type=name,
            type_label=label,
            text=self.text,
            normalised=self.normalised,
            lot_no=self.lot_no,
            citation=self.citation(),
            computed=frozenset(self.computed),
        )


class _Recording(BaseModel):
    model_config = ConfigDict(extra="ignore")

    tid: str
    method_code: str | None
    is_software: bool | None
    requirements: list[_Item]

    @field_validator("method_code")
    @classmethod
    def _known_method(cls, value: str | None) -> str | None:
        if value is not None and value not in METHOD_CODES:
            raise ValueError("not a method code of blueprint §9.7")
        return value


def parse_answer(tid: str, data: Any) -> Answer:
    try:
        recording = _Recording.model_validate(data)
    except ValidationError as error:
        raise AnswerError(f"answer for {tid}: {error}") from error
    if recording.tid != tid:
        raise AnswerError(f"answer for {tid} is about {recording.tid}")
    return Answer(
        tid=tid,
        method_code=recording.method_code,
        is_software=recording.is_software,
        requirements=tuple(item.requirement() for item in recording.requirements),
    )


class RecordedAnswers:
    """Reads recorded Claude answers from a folder. Never opens a connection."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def answer(self, tid: str) -> Answer:
        path = self._folder / f"{tid}.json"
        if not path.is_file():
            raise NoAnswerError(f"no recorded answer for {tid} in {self._folder}")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as error:
            raise AnswerError(f"recorded answer for {tid}: {error}") from error
        return parse_answer(tid, data)


def open_answers(
    folder: Path,
    *,
    live: bool = False,
    live_source: Callable[[], AnswerSource] | None = None,
) -> AnswerSource:
    """Recorded answers, unless `live` is given. The live source is built only then."""
    if not live:
        return RecordedAnswers(folder)
    if live_source is None:
        raise AnswerError(
            "no live source given: the FR-020 extractor is connected in __main__"
        )
    return live_source()
