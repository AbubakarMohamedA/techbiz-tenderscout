"""Which of the stored values of a fact count, which one is chosen, and where they disagree.

Everything here works on the `tender_fact` rows of one tender, lot and key (a "group"), loaded by
`load()` together with their citations and documents.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from django.db.models import Prefetch
from django.utils import timezone

from tenderscout.db.models import SourceCitation, TenderFact
from tenderscout.facts.observation import ALL_LOTS, ANSWERS, WITH_VALUE, State, is_date
from tenderscout.facts.sources import SourceKind

BY_ORDER = "ORDER"  # tender_fact.decided_by when no person chose

type Fact = Any  # a TenderFact row
type Groups = Mapping[tuple[str, str], Sequence[Fact]]  # (key, lot) -> its facts


def load(tender_ids: Iterable[int], key: str | None = None) -> dict[int, Groups]:
    """The facts of each tender that has any, oldest first, by key and lot."""
    citations = SourceCitation.objects.select_related("document").order_by("id")
    rows = TenderFact.objects.filter(tender_id__in=list(tender_ids))
    if key is not None:
        rows = rows.filter(key=key)
    found: dict[int, dict[tuple[str, str], list[Fact]]] = {}
    for fact in rows.order_by("id").prefetch_related(
        Prefetch("sourcecitation_set", queryset=citations)
    ):
        group = found.setdefault(fact.tender_id, {})
        group.setdefault((fact.key, fact.lot_no), []).append(fact)
    return dict(found)


def plain(fact: Fact) -> Any:
    """The value itself, without the rule of a computed one."""
    return fact.value["value"] if fact.state == State.COMPUTED else fact.value


def moment(fact: Fact) -> dt.datetime:
    """A date fact as a time. A day without a time counts from its start: never too late."""
    value = plain(fact)
    if _is_day(value):
        day = dt.datetime.fromisoformat(value)
        return day.replace(tzinfo=timezone.get_default_timezone())
    return dt.datetime.fromisoformat(value)


def is_verified(fact: Fact) -> bool:
    """Its words were found in a document. A portal notice is the source itself."""
    citations = fact.sourcecitation_set.all()
    return not citations or any(c.match != "NOT_FOUND" for c in citations)


def is_confirmed(fact: Fact) -> bool:
    """Chosen by a person."""
    return bool(fact.is_chosen and fact.decided_by and fact.decided_by != BY_ORDER)


def agree(a: Fact, b: Fact) -> bool:
    if State.NOT_APPLICABLE in (a.state, b.state):
        return bool(a.state == b.state)
    if not is_date(a.key):
        return bool(_comparable(plain(a)) == _comparable(plain(b)))
    if _is_day(plain(a)) or _is_day(plain(b)):
        return _day(moment(a)) == _day(moment(b))
    return moment(a) == moment(b)


def current(group: Iterable[Fact]) -> list[Fact]:
    """The answers that count now, strongest first. A person's choice stands alone. Else the last
    addendum replaces what came before it; addenda that arrived on one day count together,
    because nothing tells which is later."""
    facts = [f for f in group if f.state in ANSWERS]
    if confirmed := [f for f in facts if is_confirmed(f)]:
        return confirmed
    facts = [f for f in facts if not _is_superseded(f)]
    addenda = [f for f in facts if f.source_kind == SourceKind.ADDENDUM]
    if proven := [f for f in addenda if is_verified(f)]:
        last = max(_arrived(f) for f in proven)
        facts = [f for f in proven if _arrived(f) == last]
    return sorted((f for f in facts if not _is_vaguer(f, facts)), key=_strength)


def pick(group: Iterable[Fact]) -> Fact | None:
    """The fact to choose: the strongest answer, or else the strongest reason for the gap."""
    facts = list(group)
    if answers := current(facts):
        return answers[0]
    gaps = [f for f in facts if f.state not in ANSWERS and not _is_superseded(f)]
    return min(gaps, key=_strength, default=None)


def different(group: Iterable[Fact]) -> list[Fact]:
    """One fact for each different answer, the strongest for each: two or more are a conflict."""
    found: list[Fact] = []
    for fact in current(group):
        if not any(agree(fact, other) for other in found):
            found.append(fact)
    return found


def earliest(groups: Groups, key: str) -> dt.datetime | None:
    """The date alerts use (§7.1): the earliest that counts, over all lots."""
    dates = [
        moment(fact)
        for (name, _), group in groups.items()
        if name == key
        for fact in current(group)
        if fact.state in WITH_VALUE
    ]
    return min(dates, default=None)


def is_answered(groups: Groups, key: str, lot: str) -> bool:
    """There is an answer for this lot, for all lots, or (asked for all lots) for some lot."""
    return any(
        bool(current(group))
        for (name, other), group in groups.items()
        if name == key and (lot == other or ALL_LOTS in (lot, other))
    )


def _strength(fact: Fact) -> tuple[Any, ...]:
    document = max((c.document_id for c in fact.sourcecitation_set.all()), default=0)
    return (
        fact.state == State.NOT_APPLICABLE,  # a value is never lost to "not applicable"
        not is_verified(fact),
        fact.precedence,
        fact.state == State.COMPUTED,
        -document,  # the later document
        fact.pk,
    )


def _is_vaguer(fact: Fact, others: Iterable[Fact]) -> bool:
    """A day without a time, when another source gives the time on that day."""
    if (
        not is_date(fact.key)
        or fact.state not in WITH_VALUE
        or not _is_day(plain(fact))
    ):
        return False
    return any(
        other.state in WITH_VALUE and not _is_day(plain(other)) and agree(fact, other)
        for other in others
    )


def _is_superseded(fact: Fact) -> bool:
    """Every document it was read in has a newer version."""
    citations = fact.sourcecitation_set.all()
    return bool(citations) and all(
        c.document.superseded_by_id is not None for c in citations
    )


def _arrived(fact: Fact) -> dt.date:
    """The day the addendum came. An addendum always has a citation."""
    return max(_day(c.document.downloaded_at) for c in fact.sourcecitation_set.all())


def _day(at: dt.datetime) -> dt.date:
    return timezone.localdate(at)


def _is_day(value: str) -> bool:
    return "T" not in value


def _comparable(value: Any) -> Any:
    return " ".join(value.split()).casefold() if isinstance(value, str) else value
