"""The normalised form of a golden fixture: what the bot's answers are compared with."""

from __future__ import annotations

import datetime as dt
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal

ALL_LOTS = "ALL"

type PassBasis = Literal["MARKS", "SCORE", "ALL_ITEMS"]


class FixtureError(Exception):
    """A golden fixture (or a record that goes with the fixtures) is wrong."""


class HeldBackError(FixtureError):
    """A held-back tender was asked for without saying that this is an evaluation."""


@dataclass(frozen=True)
class Citation:
    file: str
    page: int | None
    snippet: str
    sheet: str | None = None


@dataclass(frozen=True)
class PassMark:
    """One technical pass mark in both forms: marks as published and score out of 100."""

    lot_no: str
    basis: PassBasis
    marks: float | None
    score: float | None
    total_marks: float | None


@dataclass(frozen=True)
class Requirement:
    stage: str
    code: str
    requirement_type: str
    type_label: str | None  # the original type name when it became OTHER_<stage>
    text: str
    normalised: Mapping[str, Any]
    lot_no: str
    citation: Citation | None
    computed: frozenset[str] = frozenset()  # `normalised` keys that were calculated


@dataclass(frozen=True)
class Fixture:
    tid: str
    held_back: bool
    verified_by: str | None
    verified_on: dt.date | None
    method_code: str
    is_software: bool
    pass_marks: tuple[PassMark, ...]
    requirements: tuple[Requirement, ...]
    document: Mapping[str, Any]  # the analysis without `bot_implications`

    @property
    def checked(self) -> bool:
        """A person checked this fixture against the tender documents (§8.3.3)."""
        return self.verified_by is not None and self.verified_on is not None

    @property
    def mandatory(self) -> tuple[Requirement, ...]:
        return tuple(r for r in self.requirements if r.stage == "MANDATORY")
