"""The verdict of a tender from its matched requirements (§11.2, ADR 0027)."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from enum import StrEnum

from tenderscout.checklists.asked import source_of
from tenderscout.eligibility.matching import Matched
from tenderscout.eligibility.outcome import Outcome, Status

ALL_LOTS = "ALL"


class Verdict(StrEnum):
    ELIGIBLE = "ELIGIBLE"
    ELIGIBLE_WITH_GAPS = "ELIGIBLE_WITH_GAPS"
    NOT_ELIGIBLE = "NOT_ELIGIBLE"
    NEEDS_REVIEW = "NEEDS_REVIEW"


@dataclass(frozen=True)
class Decision:
    verdict: Verdict
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class Case:
    """Everything the verdict of one tender rests on."""

    matches: Sequence[Matched]
    reservation: Outcome | None  # the certificate that a reserved tender needs
    days_left: int | None  # None: no source gives a closing date
    lots: frozenset[str]
    min_confidence: float

    @property
    def mandatory(self) -> list[Matched]:
        return [match for match in self.matches if is_mandatory(match)]


def decide(case: Case) -> Decision:
    """The first rule that applies gives the verdict; its reasons are cited."""
    for rule in (_cannot_tell, _not_eligible, _open_questions, _gaps, _unsure):
        if decision := rule(case):
            return decision
    return Decision(
        Verdict.ELIGIBLE, ("You meet all the requirements that were read.",)
    )


def is_mandatory(match: Matched) -> bool:
    return bool(match.requirement.stage == "MANDATORY")


def _cannot_tell(case: Case) -> Decision | None:
    if case.days_left is None:
        return _review("No source gives a closing date.")
    if not case.mandatory:
        return _review("No mandatory requirement of this tender has been read.")
    return None


def _not_eligible(case: Case) -> Decision | None:
    """A gap that cannot be closed in the days left, or an AGPO reservation not satisfied."""
    days_left = case.days_left or 0
    blocking = [m for m in case.mandatory if _blocks(m.outcome, days_left)]
    if blocking and _for_every_lot(blocking, case.lots):
        return Decision(Verdict.NOT_ELIGIBLE, _cited(blocking))
    if case.reservation and case.reservation.status is Status.NOT_MET:
        return Decision(Verdict.NOT_ELIGIBLE, (case.reservation.text,))
    return None


def _open_questions(case: Case) -> Decision | None:
    """Something mandatory that nobody has answered in the register (§15.10.3)."""
    reserved = _reserved(case, lambda one: one.unanswered)
    asked = [m for m in case.mandatory if m.outcome.unanswered]
    reasons = (*reserved, *_cited(asked))
    return Decision(Verdict.NEEDS_REVIEW, reasons) if reasons else None


def _gaps(case: Case) -> Decision | None:
    reserved = _reserved(case, lambda one: one.status is Status.PARTIAL)
    reasons = (*reserved, *_cited(m for m in case.matches if _is_gap(m)))
    return Decision(Verdict.ELIGIBLE_WITH_GAPS, reasons) if reasons else None


def _unsure(case: Case) -> Decision | None:
    sure = [float(m.requirement.confidence or 0) for m in case.mandatory]
    average = round(sum(sure) / len(sure), 6)
    if average >= case.min_confidence:
        return None
    return _review(
        f"The mandatory requirements were read with an average confidence of {average:.2f},"
        f" below {case.min_confidence:.2f}: compare them with the documents."
    )


def _blocks(outcome: Outcome, days_left: int) -> bool:
    if outcome.status is not Status.NOT_MET:
        return False
    return outcome.hard or (outcome.lead_days or 0) > days_left


def _for_every_lot(blocking: Iterable[Matched], lots: frozenset[str]) -> bool:
    """A requirement of one lot does not keep us out of the others."""
    blocked = {m.requirement.lot_no or ALL_LOTS for m in blocking}
    return ALL_LOTS in blocked or blocked >= lots


def _is_gap(match: Matched) -> bool:
    if match.outcome.status in (Status.MET, Status.NOT_APPLICABLE):
        return False
    return is_mandatory(match) or match.similar_projects


def _reserved(case: Case, applies: Callable[[Outcome], bool]) -> tuple[str, ...]:
    one = case.reservation
    return (one.text,) if one and applies(one) else ()


def _cited(matches: Iterable[Matched]) -> tuple[str, ...]:
    return tuple(
        f"{m.outcome.text} [{source_of(m.requirement).as_text()}]" for m in matches
    )


def _review(reason: str) -> Decision:
    return Decision(Verdict.NEEDS_REVIEW, (reason,))
