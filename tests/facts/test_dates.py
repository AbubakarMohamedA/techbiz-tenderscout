"""Closing dates: which one is chosen, which one alerts use, and what happens without one."""

from __future__ import annotations

import datetime as dt
from dataclasses import replace
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone

from tenderscout.audit import tender_history
from tenderscout.db.models import (
    Document,
    EligibilityAssessment,
    SourceCitation,
    Tender,
    TenderFact,
)
from tenderscout.facts import (
    Observation,
    SourceKind,
    alert_dates,
    confirm,
    deadlines,
    save_facts,
)
from tests.facts.tenders import (
    T05_ADDENDUM,
    T05_COVER,
    T17_DAYS,
    T17_INVITATION,
    T17_TDS,
    TenderInTest,
)

pytestmark = [pytest.mark.fr("FR-072"), pytest.mark.django_db]

EAT = ZoneInfo("Africa/Nairobi")
PERSON = "Bid Manager"
LATER = "2026-12-22T10:00:00+03:00"


def _eat(day: int, hour: int = 0, minute: int = 0) -> dt.datetime:
    return dt.datetime(2026, 12, day, hour, minute, tzinfo=EAT)


def _closing_at(tender: TenderInTest) -> dt.datetime | None:
    found: dt.datetime | None = Tender.objects.get(pk=tender.id).closing_at
    return found


def _addendum(tender: TenderInTest, name: str, value: str) -> Observation:
    quote = tender.quote(name, f"The closing date is now {value}")
    return Observation("closing_at", SourceKind.ADDENDUM, value, quote=quote)


@pytest.fixture
def t17() -> TenderInTest:
    tender = TenderInTest(title="Oracle support licences")
    save_facts(tender.id, [tender.seen(T17_TDS), tender.seen(T17_INVITATION)])
    return tender


@pytest.fixture
def t05() -> TenderInTest:
    """The expression of interest as first published; its addendum comes later."""
    tender = TenderInTest(title="ERP expression of interest")
    save_facts(tender.id, [tender.seen(T05_COVER)])
    return tender


def test_t17_keeps_both_dates_and_alerts_use_the_earliest_until_confirmed(
    t17: TenderInTest,
) -> None:
    assert [(f.source_kind, f.value, f.is_chosen) for f in t17.facts()] == [
        ("TDS", "2026-12-23T11:00:00+03:00", True),
        ("INVITATION", "2026-12-17T11:00:00+03:00", False),
    ]
    [line] = deadlines([t17.id])  # the board
    assert line.at == _eat(17, 11)
    assert line.text == "Thu 17 Dec 2026 11:00"
    assert line.conflict
    assert alert_dates([t17.id]) == {t17.id: _eat(17, 11)}  # the reminders
    assert _closing_at(t17) == _eat(23, 11)  # display copy of the chosen value (§7.1)

    confirm(t17.fact(SourceKind.TDS).pk, by=PERSON)
    [line] = deadlines([t17.id])
    assert (line.at, line.conflict) == (_eat(23, 11), False)
    assert alert_dates([t17.id]) == {t17.id: _eat(23, 11)}
    assert len(t17.facts()) == 2


def test_both_dates_keep_their_citations(t17: TenderInTest) -> None:
    cited = {
        c.fact.source_kind: (c.document_id, c.page, c.snippet, c.match)
        for c in SourceCitation.objects.select_related("fact")
    }
    tds, invitation = t17.documents["39571-"], t17.documents["Document_by_PE_"]
    assert cited == {
        "TDS": (tds.pk, 56, T17_TDS.snippet, "EXACT"),
        "INVITATION": (invitation.pk, 1, T17_INVITATION.snippet, "EXACT"),
    }


def test_t05_addendum_replaces_the_date_and_keeps_the_history(
    t05: TenderInTest,
) -> None:
    assert _closing_at(t05) == _eat(11, 10, 30)
    save_facts(t05.id, [t05.seen(T05_ADDENDUM)])

    assert t05.chosen().source_kind == "ADDENDUM"
    assert _closing_at(t05) == _eat(15, 10)
    [line] = deadlines([t05.id])
    assert (line.at, line.conflict) == (_eat(15, 10), False)
    original = t05.fact(SourceKind.INVITATION)
    assert (original.value, original.is_chosen) == (T05_COVER.value, False)
    assert original.sourcecitation_set.get().snippet == T05_COVER.snippet
    last = tender_history(t05.id).last()
    assert last is not None
    assert last.details["chosen"] == {
        "ALL closing_at": {"old": T05_COVER.value, "new": T05_ADDENDUM.value}
    }


def test_an_addendum_of_a_later_day_replaces_the_earlier_one(t05: TenderInTest) -> None:
    save_facts(t05.id, [t05.seen(T05_ADDENDUM)])
    first = t05.documents[T05_ADDENDUM.text]
    Document.objects.filter(pk=first.pk).update(
        downloaded_at=timezone.now() - dt.timedelta(days=3)
    )
    save_facts(t05.id, [_addendum(t05, "addendum 2", LATER)])
    [line] = deadlines([t05.id])
    assert (line.at, line.conflict) == (_eat(22, 10), False)


def test_two_addenda_of_one_day_are_a_conflict_and_the_earliest_counts(
    t05: TenderInTest,
) -> None:
    save_facts(t05.id, [t05.seen(T05_ADDENDUM), _addendum(t05, "addendum 2", LATER)])
    [line] = deadlines([t05.id])
    assert (line.at, line.conflict) == (_eat(15, 10), True)


def test_an_addendum_whose_words_are_not_found_does_not_replace_the_date(
    t05: TenderInTest,
) -> None:
    page = t05.quote("addendum 2", "Answers to questions")
    quote = replace(page, snippet="Closing on 22 December 2026")
    save_facts(
        t05.id, [Observation("closing_at", SourceKind.ADDENDUM, LATER, quote=quote)]
    )
    assert t05.chosen().source_kind == "INVITATION"
    [line] = deadlines([t05.id])
    assert (line.at, line.conflict) == (_eat(11, 10, 30), True)


def test_no_closing_date_anywhere_is_needs_review_and_date_missing() -> None:
    dated, missing = TenderInTest(), TenderInTest()
    save_facts(dated.id, [dated.seen(T17_TDS)])
    refers = "Tenders close on the date and time specified in the tender notice"
    unknown = Observation(
        "closing_at",
        SourceKind.INVITATION,
        words="specified in the tender notice",
        quote=missing.quote("invitation", refers),
    )
    save_facts(missing.id, [unknown])
    assert missing.chosen().state == "PORTAL_ONLY"
    verdicts = EligibilityAssessment.objects.values_list("tender_id", "verdict")
    assert list(verdicts) == [(missing.id, "NEEDS_REVIEW")]
    board = deadlines([missing.id, dated.id])
    assert [(line.tender_id, line.at, line.text) for line in board] == [
        (dated.id, _eat(23, 11), "Wed 23 Dec 2026 11:00"),
        (missing.id, None, "date missing"),
    ]
    assert alert_dates([missing.id]) == {}

    # Saving again changes nothing; a date from the portal ends the review.
    save_facts(missing.id, [unknown])
    assert EligibilityAssessment.objects.count() == 1
    portal = Observation("closing_at", SourceKind.PORTAL_NOTICE, "2026-12-18T10:01:00")
    save_facts(missing.id, [portal])
    assert not EligibilityAssessment.objects.exists()
    assert _closing_at(missing) == _eat(18, 10, 1)


def test_a_date_the_crawler_stored_on_the_tender_is_not_missing() -> None:
    tender = TenderInTest(closing_at=_eat(18, 12))
    save_facts(tender.id, [])
    assert not EligibilityAssessment.objects.exists()
    assert tender.questions() == []
    [line] = deadlines([tender.id])
    assert line.at == _eat(18, 12)
    assert _closing_at(tender) == _eat(18, 12)


def test_a_date_that_its_source_takes_back_is_missing_again() -> None:
    tender = TenderInTest()
    seen = Observation("closing_at", SourceKind.PORTAL_NOTICE, "2026-12-18T10:00:00")
    save_facts(tender.id, [seen])
    save_facts(tender.id, [replace(seen, value=None)])
    assert _closing_at(tender) is None
    assert [line.text for line in deadlines([tender.id])] == ["date missing"]


def test_a_day_without_a_time_agrees_with_the_same_day_with_a_time() -> None:
    tender = TenderInTest()
    quote = tender.quote("tds", "Closing: 23 December 2026")
    save_facts(
        tender.id,
        [Observation("closing_at", SourceKind.TDS, "2026-12-23", quote=quote)],
    )
    assert _closing_at(tender) == _eat(23)  # the start of the day: never too late
    timed = replace(T17_TDS, source=SourceKind.INVITATION)
    save_facts(tender.id, [tender.seen(timed)])
    [line] = deadlines([tender.id])
    assert (line.at, line.conflict) == (_eat(23, 11), False)
    assert _closing_at(tender) == _eat(23, 11)


def test_dates_per_lot_give_the_earliest_of_all_lots() -> None:
    tender = TenderInTest()
    dates = {"1": "2026-12-23T11:00:00+03:00", "2": "2026-12-21T11:00:00+03:00"}
    save_facts(
        tender.id,
        [
            Observation("closing_at", SourceKind.PORTAL_NOTICE, value, lot_no=lot)
            for lot, value in dates.items()
        ],
    )
    [line] = deadlines([tender.id])
    assert (line.at, line.conflict) == (_eat(21, 11), False)
    assert _closing_at(tender) == _eat(21, 11)
    assert tender.questions() == []


def test_the_dates_of_lots_that_are_taken_back_leave_no_copy() -> None:
    tender = TenderInTest()
    seen = Observation("closing_at", SourceKind.PORTAL_NOTICE, LATER, lot_no="1")
    save_facts(tender.id, [seen])
    save_facts(tender.id, [replace(seen, value=None)])
    assert _closing_at(tender) is None


def test_not_applicable_never_takes_the_closing_date_away(t05: TenderInTest) -> None:
    quote = t05.quote("addendum 1", "Closing date: N/A")
    save_facts(
        t05.id,
        [Observation("closing_at", SourceKind.ADDENDUM, words="N/A", quote=quote)],
    )
    assert t05.fact(SourceKind.ADDENDUM).state == "NOT_STATED"
    assert [line.at for line in deadlines([t05.id])] == [_eat(11, 10, 30)]


def test_a_computed_date_is_marked_and_shows_its_rule(t17: TenderInTest) -> None:
    save_facts(t17.id, [t17.seen(T17_DAYS)])
    until = t17.chosen("bid_validity_until")
    assert until.state == "COMPUTED"
    assert until.value == {
        "value": "2027-06-21",
        "rule": "closing_at (2026-12-23) + bid_validity_days (180)",
    }
    snippets = {c.snippet for c in until.sourcecitation_set.all()}
    assert snippets == {T17_TDS.snippet, T17_DAYS.snippet}

    # It follows its inputs.
    confirm(t17.fact(SourceKind.INVITATION).pk, by=PERSON)
    assert t17.chosen("bid_validity_until").value["value"] == "2027-06-15"
    with pytest.raises(ValueError, match="computed"):
        confirm(t17.chosen("bid_validity_until").pk, by=PERSON)


def test_a_computed_date_goes_when_the_number_of_days_goes(t17: TenderInTest) -> None:
    seen = t17.seen(T17_DAYS)
    save_facts(t17.id, [seen])
    save_facts(t17.id, [replace(seen, value=None, words="[INSERT DAYS]")])
    assert t17.facts("bid_validity_until") == []


def test_a_reader_gives_a_computed_date_with_its_rule() -> None:
    tender = TenderInTest()
    computed = Observation(
        "clarification_deadline",
        SourceKind.TDS,
        "2026-12-14",
        rule="three days before closing_at",
        quote=tender.quote("tds", "THREE DAYS BEFORE TENDER CLOSING DATE"),
    )
    save_facts(tender.id, [computed])
    fact = tender.chosen("clarification_deadline")
    assert fact.state == "COMPUTED"
    assert fact.value["rule"] == "three days before closing_at"
    assert alert_dates([tender.id], "clarification_deadline") == {tender.id: _eat(14)}


def test_a_persons_choice_survives_processing_the_tender_again(
    t17: TenderInTest,
) -> None:
    confirm(t17.fact(SourceKind.INVITATION).pk, by=PERSON)
    ids = [f.pk for f in t17.facts()]
    save_facts(t17.id, [t17.seen(T17_TDS), t17.seen(T17_INVITATION)])
    assert [f.pk for f in t17.facts()] == ids
    assert (t17.chosen().source_kind, t17.chosen().decided_by) == ("INVITATION", PERSON)

    # Not even another reading of the same document, or a change on the portal, ends it.
    misread = replace(T17_INVITATION, value="2026-12-18T11:00:00+03:00")
    portal = Observation("closing_at", SourceKind.PORTAL_NOTICE, LATER)
    save_facts(t17.id, [t17.seen(misread), portal])
    assert (t17.chosen().value, t17.chosen().decided_by) == (
        T17_INVITATION.value,
        PERSON,
    )
    assert [line.at for line in deadlines([t17.id])] == [_eat(17, 11)]


def test_an_addendum_that_changes_the_fact_ends_a_persons_choice(
    t17: TenderInTest,
) -> None:
    confirm(t17.fact(SourceKind.TDS).pk, by=PERSON)
    save_facts(t17.id, [_addendum(t17, "addendum 1", T17_TDS.value)])  # the same date
    assert t17.chosen().decided_by == PERSON
    save_facts(t17.id, [_addendum(t17, "addendum 2", "2027-01-08T11:00:00+03:00")])
    assert t17.chosen().source_kind == "ADDENDUM"
    assert not TenderFact.objects.filter(decided_by=PERSON).exists()


def test_an_addendum_about_another_fact_leaves_a_persons_choice(
    t17: TenderInTest,
) -> None:
    confirm(t17.fact(SourceKind.INVITATION).pk, by=PERSON)
    quote = t17.quote("addendum 1", "Tender validity is now 90 days")
    days = Observation("bid_validity_days", SourceKind.ADDENDUM, 90, quote=quote)
    save_facts(t17.id, [days])
    assert t17.chosen().decided_by == PERSON


def test_a_person_can_prefer_another_value_to_the_addendum(t05: TenderInTest) -> None:
    addendum = t05.seen(T05_ADDENDUM)
    save_facts(t05.id, [addendum])
    confirm(t05.fact(SourceKind.INVITATION).pk, by=PERSON)
    save_facts(t05.id, [addendum])  # known when the person decided
    assert t05.chosen().source_kind == "INVITATION"


def test_confirming_needs_a_person_and_is_audited(t17: TenderInTest) -> None:
    fact = t17.fact(SourceKind.INVITATION)
    for nobody in ("", " ", "SYSTEM", "ORDER"):
        with pytest.raises(ValueError, match="person"):
            confirm(fact.pk, by=nobody)
    confirm(fact.pk, by=PERSON)
    decision = tender_history(t17.id).filter(action="DECISION").get()
    assert (decision.actor, decision.entity_id) == (PERSON, str(fact.pk))
