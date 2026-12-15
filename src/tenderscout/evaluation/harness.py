"""Measures the bot's answers against the golden fixtures, one result per tender."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from tenderscout.evaluation.answers import Answer, AnswerSource, NoAnswerError
from tenderscout.evaluation.matching import MatchResult, match_requirements
from tenderscout.evaluation.model import Fixture, Requirement
from tenderscout.evaluation.numbers import unstated_in
from tenderscout.evaluation.sources import SourceLookup


def share(part: int, whole: int) -> float | None:
    return part / whole if whole else None


@dataclass(frozen=True)
class TenderResult:
    fixture: Fixture
    answer: Answer
    mandatory: MatchResult
    unverified: tuple[Requirement, ...]  # no citation, or its words are not there
    loose_numbers: tuple[tuple[Requirement, str, Any], ...]

    @property
    def tid(self) -> str:
        return self.fixture.tid

    @property
    def found(self) -> int:
        return len(self.mandatory.matched)

    @property
    def expected(self) -> int:
        return len(self.fixture.mandatory)

    @property
    def recall(self) -> float | None:
        return share(self.found, self.expected)


@dataclass(frozen=True)
class Report:
    fixtures: tuple[Fixture, ...]
    results: tuple[TenderResult, ...]
    unanswered: tuple[str, ...]
    sources_checked: bool

    def select(self, held_back: bool | None = None) -> list[TenderResult]:
        return [r for r in self.results if held_back in (None, r.fixture.held_back)]

    def recall(self, held_back: bool | None = None) -> float | None:
        """Mandatory recall over all items of the selected tenders (A5)."""
        results = self.select(held_back)
        return share(sum(r.found for r in results), sum(r.expected for r in results))

    def precision(self) -> float | None:
        answered = sum(
            r.stage == "MANDATORY" for t in self.results for r in t.answer.requirements
        )
        return share(sum(r.found for r in self.results), answered)


def evaluate(
    fixtures: Iterable[Fixture],
    answers: AnswerSource,
    sources: SourceLookup | None,
) -> Report:
    """`sources` None: the source packs are missing, so no citation could be checked."""
    fixtures = tuple(fixtures)
    results: list[TenderResult] = []
    unanswered: list[str] = []
    for fixture in fixtures:
        try:
            answer = answers.answer(fixture.tid)
        except NoAnswerError:
            unanswered.append(fixture.tid)
        else:
            results.append(_measure(fixture, answer, sources))
    return Report(fixtures, tuple(results), tuple(unanswered), sources is not None)


def _measure(
    fixture: Fixture, answer: Answer, sources: SourceLookup | None
) -> TenderResult:
    mandatory = [r for r in answer.requirements if r.stage == "MANDATORY"]
    return TenderResult(
        fixture=fixture,
        answer=answer,
        mandatory=match_requirements(fixture.mandatory, mandatory),
        unverified=_unverified(fixture.tid, answer.requirements, sources),
        loose_numbers=tuple(
            (r, key, number)
            for r in answer.requirements
            for key, number in unstated_in(r)
        ),
    )


def _unverified(
    tid: str, requirements: Sequence[Requirement], sources: SourceLookup | None
) -> tuple[Requirement, ...]:
    def verified(requirement: Requirement) -> bool:
        cite = requirement.citation
        if cite is None:
            return False
        if sources is None:  # reported for the whole run
            return True
        return sources.find(tid, cite.file, cite.page, cite.snippet) != "NOT_FOUND"

    return tuple(r for r in requirements if not verified(r))
