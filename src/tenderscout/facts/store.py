"""Saves what was read about a tender and keeps everything that follows from it up to date: the
chosen facts, computed dates, display copies on `tender`, the review mark and the questions."""

from __future__ import annotations

import datetime as dt
import json
from collections.abc import Iterable, Mapping, Sequence
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.utils import timezone

from tenderscout.audit import SYSTEM, Action, record
from tenderscout.db.models import (
    Document,
    EligibilityAssessment,
    SourceCitation,
    Tender,
    TenderFact,
)
from tenderscout.documents.quotes import find_quote
from tenderscout.facts.choice import (
    BY_ORDER,
    Fact,
    Groups,
    agree,
    earliest,
    is_confirmed,
    load,
    moment,
    pick,
    plain,
)
from tenderscout.facts.observation import (
    ALL_LOTS,
    ANSWERS,
    CLOSING,
    WITH_VALUE,
    Observation,
    Quote,
    State,
)
from tenderscout.facts.questions import questions, update_questions
from tenderscout.facts.scores import update_tables
from tenderscout.facts.sources import SourceKind, precedence

DAYS, UNTIL = "bid_validity_days", "bid_validity_until"
MAX_DAYS = 3650
# model_version of the assessment that says the closing date is missing (§7.1).
DATE_MISSING_RULE = "rule:date-missing"

# tender_fact.key -> its display copy on `tender` (§7.1) and, for numbers, the column's limit.
_COPIED_NUMBERS = {
    "passmark": Decimal(10) ** 3,
    "tender_security_amount": Decimal(10) ** 16,
}

type _Place = tuple[str, int | None, str, str]  # source, document, key, lot
type _Chosen = dict[tuple[str, str], Fact]


def save_facts(tender_id: int, observations: Iterable[Observation]) -> None:
    """Store what was seen in one or more sources of a tender.

    For each source, document, key and lot in `observations`, give everything that is stated there:
    it replaces what was read there before. Other places and facts stay as they are, so portal
    adapters and extractors can call this independently. Saving the same again changes nothing."""
    seen = list(observations)
    with transaction.atomic():
        tender = Tender.objects.select_for_update().get(pk=tender_id)
        _check_documents(tender_id, seen)
        before = load([tender_id]).get(tender_id, {})
        removed, added = _store(tender_id, before, seen)
        _settle(
            tender,
            before,
            audit={
                "added": added,
                "removed": [
                    {"key": f.key, "source": f.source_kind, "value": f.value}
                    for f in removed
                ],
            },
        )


def confirm(fact_id: int, *, by: str) -> None:
    """A person decides that this value is the right one. It stays chosen when the tender is
    processed again, until a new addendum changes the fact. `by` is a role or staff ID."""
    person = by.strip()
    if not person or person in (SYSTEM, BY_ORDER):
        raise ValueError("a fact is confirmed by a person: give a role")
    with transaction.atomic():
        tender_id = TenderFact.objects.values_list("tender_id", flat=True).get(
            pk=fact_id
        )
        tender = Tender.objects.select_for_update().get(pk=tender_id)
        fact: Fact = TenderFact.objects.get(pk=fact_id)
        if _is_derived(fact):
            raise ValueError("this date is computed: confirm the facts it comes from")
        if fact.state not in ANSWERS:
            raise ValueError("this source gives no value to confirm")
        before = load([tender.pk])[tender.pk]
        _choose(before[(fact.key, fact.lot_no)], fact, person)
        record(
            Action.DECISION,
            actor=person,
            entity="tender_fact",
            entity_id=fact.pk,
            tender_id=tender.pk,
            details={"key": fact.key, "lot": fact.lot_no, "value": fact.value},
        )
        _settle(tender, before)


def _check_documents(tender_id: int, seen: Sequence[Observation]) -> None:
    ids = {o.quote.document_id for o in seen if o.quote}
    known = Document.objects.filter(pk__in=ids, tender_id=tender_id).count()
    if known != len(ids):
        raise ValueError("a quote is from a document of another tender, or of none")


# What was read


def _store(
    tender_id: int, groups: Groups, seen: Sequence[Observation]
) -> tuple[list[Fact], int]:
    """Replace the facts of the places that were read; return those removed, and how many are
    new. Facts that are still stated keep their row, and so does a person's choice."""
    stored: dict[_Place, list[Fact]] = {}
    for fact in (f for group in groups.values() for f in group if not _is_derived(f)):
        stored.setdefault(_place_of(fact), []).append(fact)
    removed: list[Fact] = []
    added = 0
    for place, values in _by_place(seen).items():
        old = {_identity(f.state, f.value): f for f in stored.get(place, [])}
        for identity, same in values.items():
            fact = old.pop(identity, None)
            if fact is None:
                fact = _create(tender_id, same[0])
                added += 1
                _end_outdated_choice(groups, fact)
            _cite(fact, [o.quote for o in same if o.quote])
        removed += [f for f in old.values() if not is_confirmed(f)]
    TenderFact.objects.filter(pk__in=[f.pk for f in removed]).delete()
    return removed, added


def _by_place(
    seen: Sequence[Observation],
) -> dict[_Place, dict[str, list[Observation]]]:
    places: dict[_Place, dict[str, list[Observation]]] = {}
    for o in seen:
        document_id = o.quote.document_id if o.quote else None
        values = places.setdefault((o.source, document_id, o.key, o.lot_no), {})
        values.setdefault(_identity(o.state, o.stored_value), []).append(o)
    return places


def _place_of(fact: Fact) -> _Place:
    document_id = next((c.document_id for c in fact.sourcecitation_set.all()), None)
    return (fact.source_kind, document_id, fact.key, fact.lot_no)


def _identity(state: str, value: Any) -> str:
    return json.dumps([state, value], sort_keys=True)


def _create(tender_id: int, seen: Observation) -> Fact:
    return TenderFact.objects.create(
        tender_id=tender_id,
        lot_no=seen.lot_no,
        key=seen.key,
        value=seen.stored_value,
        state=seen.state,
        source_kind=seen.source,
        precedence=precedence(seen.key, seen.source),
    )


def _cite(fact: Fact, quotes: Sequence[Quote]) -> None:
    wanted = [
        (
            q.document_id,
            q.page,
            q.sheet,
            q.snippet,
            find_quote(q.document_id, q.snippet, page=q.page, sheet=q.sheet),
        )
        for q in dict.fromkeys(quotes)
    ]
    _save_citations(fact, wanted)


def _save_citations(fact: Fact, wanted: Sequence[tuple[Any, ...]]) -> None:
    """(document, page, sheet, snippet, match) of each. Rows are written only for a change."""
    columns = ("document_id", "page", "sheet", "snippet", "match")
    rows = SourceCitation.objects.filter(fact=fact)
    if list(rows.order_by("id").values_list(*columns)) != list(wanted):
        rows.delete()
        SourceCitation.objects.bulk_create(
            SourceCitation(fact=fact, **dict(zip(columns, values, strict=True)))
            for values in wanted
        )


def _end_outdated_choice(groups: Groups, new: Fact) -> None:
    """An addendum that was not known when a person chose, and says something else."""
    if new.source_kind != SourceKind.ADDENDUM or new.state not in ANSWERS:
        return
    for fact in groups.get((new.key, new.lot_no), []):
        if is_confirmed(fact) and not agree(fact, new):
            fact.is_chosen, fact.decided_by = False, None
            fact.save(update_fields=["is_chosen", "decided_by"])


# What follows from it


def _settle(
    tender: Any, before: Groups, audit: Mapping[str, Any] | None = None
) -> None:
    """`before` are the facts as they were; `audit` is what was stored since."""
    old = _values(before)
    _choose_all(tender.pk)
    _derive(tender.pk)
    _choose_all(tender.pk)
    groups = load([tender.pk]).get(tender.pk, {})
    new = _values(groups)
    _copy_to_tender(tender, old, groups)
    update_tables(tender.pk)
    missing = earliest(groups, CLOSING) is None and tender.closing_at is None
    _mark_missing_date(tender.pk, missing)
    update_questions(tender.pk, questions(groups, closing_missing=missing))
    changes = {
        f"{lot} {key}": {"old": old.get((key, lot)), "new": new.get((key, lot))}
        for key, lot in sorted(old.keys() | new.keys())
        if old.get((key, lot)) != new.get((key, lot))
    }
    if audit is not None and (changes or any(audit.values())):
        record(
            Action.EXTRACTION,
            actor=SYSTEM,
            entity="tender",
            entity_id=tender.pk,
            details={**audit, "chosen": changes},
        )


def _chosen(groups: Groups) -> _Chosen:
    """The chosen facts that have a value."""
    return {
        place: fact
        for place, group in groups.items()
        for fact in group
        if fact.is_chosen and fact.state in WITH_VALUE
    }


def _values(groups: Groups) -> dict[tuple[str, str], Any]:
    return {place: fact.value for place, fact in _chosen(groups).items()}


def _choose_all(tender_id: int) -> None:
    for group in load([tender_id]).get(tender_id, {}).values():
        fact = pick(group)
        if fact is not None and is_confirmed(fact):
            continue
        _choose(group, fact, BY_ORDER)


def _choose(group: Sequence[Fact], chosen: Fact | None, by: str) -> None:
    """Writes only what changes. The old choice goes first: only one may be chosen."""
    others = [f.pk for f in group if f.is_chosen and (not chosen or f.pk != chosen.pk)]
    if others:
        TenderFact.objects.filter(pk__in=others).update(
            is_chosen=False, decided_by=None
        )
    if chosen and (not chosen.is_chosen or chosen.decided_by != by):
        TenderFact.objects.filter(pk=chosen.pk).update(is_chosen=True, decided_by=by)


def _is_derived(fact: Fact) -> bool:
    """The end of the bid validity as computed by `_derive`, not read in a document."""
    return bool(
        fact.key == UNTIL
        and fact.state == State.COMPUTED
        and fact.value["rule"].startswith(f"{CLOSING} (")
    )


def _derive(tender_id: int) -> None:
    """Bid validity in days + closing date = last day of validity, with the citations of both."""
    groups = load([tender_id]).get(tender_id, {})
    chosen = _chosen(groups)
    stored = {f.lot_no: f for group in groups.values() for f in group if _is_derived(f)}
    for (key, lot), days in chosen.items():
        closing = chosen.get((CLOSING, lot)) or chosen.get((CLOSING, ALL_LOTS))
        if key != DAYS or closing is None or not _is_number_of_days(plain(days)):
            continue
        start = timezone.localdate(moment(closing))
        value = {
            "value": (start + dt.timedelta(days=plain(days))).isoformat(),
            "rule": f"{CLOSING} ({start}) + {DAYS} ({plain(days)})",
        }
        fact = stored.pop(lot, None) or TenderFact(
            tender_id=tender_id, lot_no=lot, key=UNTIL, state=State.COMPUTED
        )
        source = SourceKind(days.source_kind)
        if (fact.value, fact.source_kind) != (value, source):
            fact.value, fact.source_kind = value, source
            fact.precedence = precedence(UNTIL, source)
            fact.save()
        _save_citations(
            fact,
            [
                (c.document_id, c.page, c.sheet, c.snippet, c.match)
                for basis in (closing, days)
                for c in basis.sourcecitation_set.all()
            ],
        )
    TenderFact.objects.filter(pk__in=[f.pk for f in stored.values()]).delete()


def _is_number_of_days(value: Any) -> bool:
    return type(value) is int and 0 < value <= MAX_DAYS


def _copy_to_tender(tender: Any, old: Mapping[Any, Any], groups: Groups) -> None:
    """The display copies of §7.1. What a crawler wrote there stays while there is no fact."""
    chosen = _chosen(groups)
    copies: dict[str, Any] = {}
    dates = {lot: moment(f) for (key, lot), f in chosen.items() if key == CLOSING}
    if dates:
        copies[CLOSING] = dates.get(ALL_LOTS) or min(dates.values())
    for key, limit in _COPIED_NUMBERS.items():
        if fact := chosen.get((key, ALL_LOTS)):
            copies[key] = _number(plain(fact), limit)
    for key, lot in old:
        # The copy of a value that no source gives any more.
        if key == CLOSING or (key in _COPIED_NUMBERS and lot == ALL_LOTS):
            copies.setdefault(key, None)
    changed = [key for key, value in copies.items() if getattr(tender, key) != value]
    for key in changed:
        setattr(tender, key, copies[key])
    if changed:
        tender.save(update_fields=changed)


def _number(value: Any, limit: Decimal) -> Decimal | None:
    """A value per lot or on a scale of its own does not fit in one column (FR-073)."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    number = Decimal(str(value))
    return number.quantize(Decimal("0.01")) if 0 <= number < limit else None


def _mark_missing_date(tender_id: int, missing: bool) -> None:
    """Without a closing date the tender is NEEDS_REVIEW, until there is one."""
    marks = EligibilityAssessment.objects.filter(
        tender_id=tender_id, model_version=DATE_MISSING_RULE
    )
    if not missing:
        marks.delete()
    elif not marks.exists():
        EligibilityAssessment.objects.create(
            tender_id=tender_id,
            verdict="NEEDS_REVIEW",
            summary="No source gives a closing date.",
            model_version=DATE_MISSING_RULE,
        )
