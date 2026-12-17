"""The mandatory gate of the Estimated Score (§11.9.1, step 1)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum

from tenderscout.eligibility.matching import Matched
from tenderscout.eligibility.outcome import Outcome, Status
from tenderscout.eligibility.verdict import ALL_LOTS, Case, cited


class Mandatory(StrEnum):
    """`tender_score.mandatory_status`."""

    PASS = "PASS"  # noqa: S105 - not a password
    FAIL = "FAIL"
    NOT_CONFIRMED = "NOT_CONFIRMED"


@dataclass(frozen=True)
class Gate:
    status: Mandatory
    met: int
    total: int
    reasons: tuple[str, ...] = ()  # what is not met, the worst first
    # Not a pass yet, but nothing is unknown and every gap can be closed in `fix_days`.
    fixable: bool = False
    fix_days: int = 0


def gate_of(case: Case, lot: str) -> Gate:
    """Of one lot, or of the whole tender. A gap that is open but not refused (a security to
    arrange, a question to answer) is not confirmed, as it is no pass either."""
    asked = [m for m in case.mandatory if _counts(m, lot)]
    reserved = case.reservation
    outcomes = [m.outcome for m in asked] + ([reserved] if reserved else [])
    met = sum(m.outcome.status is Status.MET for m in asked)
    if not asked:
        reason = "No mandatory requirement of this tender has been read."
        return Gate(Mandatory.NOT_CONFIRMED, 0, 0, (reason,))
    missing = [one for one in outcomes if one.status is not Status.MET]
    if not missing:
        return Gate(Mandatory.PASS, met, len(asked))
    refused = any(one.status is Status.NOT_MET for one in missing)
    wrong_group = reserved is not None and reserved.status is Status.NOT_MET
    fixable = (
        case.days_left is not None
        and not wrong_group
        and all(_can_be_closed(one) for one in missing)
    )
    days = max(one.lead_days or 0 for one in missing)
    return Gate(
        Mandatory.FAIL if refused else Mandatory.NOT_CONFIRMED,
        met,
        len(asked),
        _reasons(asked, reserved),
        fixable,
        math.ceil(days) if fixable else 0,
    )


def _counts(match: Matched, lot: str) -> bool:
    of_lot = match.requirement.lot_no or ALL_LOTS
    here = ALL_LOTS in (lot, of_lot) or of_lot == lot
    return here and match.outcome.status is not Status.NOT_APPLICABLE


def _can_be_closed(one: Outcome) -> bool:
    if one.status is Status.PARTIAL:
        return True
    in_time = one.lead_days is None or math.isfinite(one.lead_days)
    return one.status is Status.NOT_MET and not one.hard and in_time


def _reasons(asked: list[Matched], reserved: Outcome | None) -> tuple[str, ...]:
    found = [reserved.text] if reserved and reserved.status is not Status.MET else []
    refused = [m for m in asked if m.outcome.status is Status.NOT_MET]
    others = [m for m in asked if m.outcome.status in (Status.UNKNOWN, Status.PARTIAL)]
    return (*found, *cited(refused), *cited(others))
