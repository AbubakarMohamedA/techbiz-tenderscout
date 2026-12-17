"""How evaluators would mark us on one criterion of a tender's scoring table (§11.9.1, step 2).

- CERTAIN: worked out from our answers, figures, staff and portfolio with the tender's points.
- ASSUMED: evaluators judge it, or the bot cannot compare it yet: a share of the points.
- WAITING: it depends on an answer nobody has given, or a person has to read the points: 0 for now.

Our own figures are never written into a reason: it is stored and sent.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Any

from tenderscout.catalogue.matching import match
from tenderscout.checklists.asked import Source
from tenderscout.db.models import Requirement
from tenderscout.eligibility.bands import Scale, Unit, read_bands, states_points
from tenderscout.eligibility.matching import Recorded, match_requirement
from tenderscout.eligibility.outcome import Outcome, Status
from tenderscout.eligibility.projects import NO_EVIDENCE, count_fitting
from tenderscout.eligibility.register import Asks, hold_against
from tenderscout.eligibility.staff import most_years, states_a_threshold
from tenderscout.eligibility.wording import Topic, stated_in, topic_of

ICTA = "ICTA_ACCREDITATION"
_TYPES = {Topic.STAFF: "KEY_STAFF", Topic.PROJECTS: "SIMILAR_PROJECTS"}
_AUDITED = re.compile(r"\baudited\b", re.IGNORECASE)
_BY_HAND = "The bot cannot work out these points: mark them by hand."
_PUBLISHED = "By the points the tender publishes"
_ZERO = Decimal(0)


class Kind(StrEnum):
    CERTAIN = "CERTAIN"
    ASSUMED = "ASSUMED"
    WAITING = "WAITING"


@dataclass(frozen=True)
class Item:
    """One line of a scoring table, or one requirement where there is no table."""

    text: str
    max_marks: Decimal
    source: Source
    code: str | None = None
    min_score: Decimal | None = None
    bands: Any = None
    is_objective: bool | None = None
    requirement: Requirement | None = None
    criterion_id: int | None = None
    citation_id: int | None = None
    is_item: bool = False  # pass or fail, without marks of its own


@dataclass(frozen=True)
class Mark:
    item: Item
    kind: Kind
    marks: Decimal
    why: str

    @property
    def missed(self) -> Decimal:
        return self.item.max_marks - self.marks


@dataclass(frozen=True)
class _Criterion:
    """An item with what its words ask for."""

    item: Item
    topic: Topic
    requirement: Requirement
    asks: Asks

    @property
    def keys(self) -> set[str]:
        """The items of the Compliance Catalogue that it asks for."""
        return match(self.requirement.requirement_type, self.requirement.text)[0]


def mark(item: Item, recorded: Recorded, assumed_pct: int) -> Mark:
    one = _read(item)
    judged = one.topic is Topic.JUDGED and item.is_objective is None
    if judged or item.is_objective is False:
        return _assumed(item, assumed_pct, "Evaluators judge this.")
    if one.topic is Topic.PRODUCT and not item.is_objective:
        return _assumed(item, assumed_pct, "Not compared with what our systems do.")
    if scale := read_bands(item.text, item.bands, item.max_marks):
        return _by_scale(one, scale, recorded)
    if one.topic is Topic.JUDGED or states_points(
        item.text, item.bands, item.max_marks
    ):
        return _waiting(item, _BY_HAND)
    return _all_or_nothing(one, recorded, assumed_pct)


def _read(item: Item) -> _Criterion:
    """The linked requirement says best what is asked. Without one the criterion's words do."""
    linked = item.requirement
    topic = topic_of(item.text, linked.requirement_type if linked else None)
    asked = linked or Requirement(
        stage="TECHNICAL",
        requirement_type=_TYPES.get(topic, "OTHER_TECHNICAL"),
        text=item.text,
        normalised=stated_in(item.text, topic),
    )
    return _Criterion(item, topic, asked, Asks.of(asked.text, asked.normalised))


def _all_or_nothing(one: _Criterion, recorded: Recorded, assumed_pct: int) -> Mark:
    """The tender publishes no points for part of it: all if we meet it, else none."""
    item, outcome = one.item, match_requirement(one.requirement, recorded).outcome
    if outcome.status is Status.MET:
        if _is_settled(one, outcome):
            return Mark(item, Kind.CERTAIN, item.max_marks, outcome.text)
        why = f"{outcome.text} The tender does not say what earns which points."
        return _assumed(item, assumed_pct, why)
    if outcome.status in (Status.UNKNOWN, Status.NOT_APPLICABLE):
        return _waiting(item, outcome.text)
    return Mark(item, Kind.CERTAIN, _ZERO, outcome.text)


def _is_settled(one: _Criterion, outcome: Outcome) -> bool:
    """Whether meeting it is all there is: "four projects", not "evidence of projects"."""
    if one.topic is Topic.STAFF:
        return states_a_threshold(one.asks)
    if one.topic is Topic.PROJECTS:
        return one.asks.largest("count", "min_value_kes") is not None
    return outcome.key is not None


# With the tender's own points -------------------------------------------------------------------


def _by_scale(one: _Criterion, scale: Scale, recorded: Recorded) -> Mark:
    if key := _figure_for(one, scale.unit):
        return _by_figure(key, one, scale, recorded)
    if scale.unit is Unit.COUNT and one.topic is Topic.PROJECTS:
        return _by_projects(one, scale, recorded)
    if scale.unit is Unit.YEARS and one.topic is Topic.STAFF:
        return _by_staff(one, scale)
    if scale.unit is Unit.GRADE and ICTA in one.keys:
        return _by_grade(one, scale, recorded)
    return _waiting(one.item, _BY_HAND)


def _figure_for(one: _Criterion, unit: Unit) -> str | None:
    """The figure of the register that the points go by, if they go by one."""
    if unit is Unit.COUNT and _AUDITED.search(one.item.text):
        return "AUDITED_ACCOUNTS_YEARS"
    if unit is Unit.YEARS and one.topic is not Topic.STAFF:
        of_the_firm = one.topic is Topic.PROJECTS or "YEARS_IN_BUSINESS" in one.keys
        return "YEARS_IN_BUSINESS" if of_the_firm else None
    if unit is Unit.KES and "TURNOVER_AVG_3Y" in one.keys:
        return "TURNOVER_AVG_3Y"
    return None


def _by_figure(key: str, one: _Criterion, scale: Scale, recorded: Recorded) -> Mark:
    row = recorded.row(key)
    if row.number_value is None:
        asked = hold_against(row, one.asks, recorded.days, None).text
        return _waiting(one.item, f"The figure is needed: {asked}")
    why = f"{_PUBLISHED}, with {key} of the register."
    return Mark(one.item, Kind.CERTAIN, scale.marks(Decimal(row.number_value)), why)


def _by_projects(one: _Criterion, scale: Scale, recorded: Recorded) -> Mark:
    count = count_fitting(
        one.asks,
        recorded.days,
        reference="CLIENT_REFERENCES" in one.keys,
        certificate="COMPLETION_CERTIFICATES" in one.keys,
    )
    if count is None:
        return _waiting(one.item, f"Past projects: {NO_EVIDENCE}")
    why = (
        f"{_PUBLISHED}: {count} past projects fit. Check that they are similar enough."
    )
    return Mark(one.item, Kind.CERTAIN, scale.marks(Decimal(count)), why)


def _by_staff(one: _Criterion, scale: Scale) -> Mark:
    found = most_years(one.asks)
    if found is None:
        return _waiting(one.item, _BY_HAND)
    if found.years is None:
        return _waiting(one.item, found.text)
    why = f"{_PUBLISHED}. {found.text}"
    return Mark(one.item, Kind.CERTAIN, scale.marks(Decimal(found.years)), why)


def _by_grade(one: _Criterion, scale: Scale, recorded: Recorded) -> Mark:
    row = recorded.row(ICTA)
    nothing_asked = Asks.of("", None)
    held = hold_against(
        row, nothing_asked, recorded.days, recorded.lead_times.get(ICTA)
    )
    if held.status is Status.UNKNOWN:
        return _waiting(one.item, held.text)
    if held.status is not Status.MET:
        return Mark(one.item, Kind.CERTAIN, _ZERO, held.text)
    grades = set(re.findall(r"\d+", row.text_value or ""))
    if len(grades) != 1:
        return _waiting(
            one.item, f"Our grade is not recorded, or there are several ({ICTA})."
        )
    why = f"{_PUBLISHED}. {held.text}"
    return Mark(one.item, Kind.CERTAIN, scale.marks(Decimal(grades.pop())), why)


def _assumed(item: Item, pct: int, why: str) -> Mark:
    return Mark(item, Kind.ASSUMED, item.max_marks * pct / 100, why)


def _waiting(item: Item, why: str) -> Mark:
    return Mark(item, Kind.WAITING, _ZERO, why)
