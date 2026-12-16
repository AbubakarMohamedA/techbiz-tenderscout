"""Conflicts and gaps become questions for our own team; nothing goes to the procuring entity."""

from __future__ import annotations

from typing import Any

import pytest
from django.core import mail

from tenderscout.db.models import LlmTask, Notification, OpenQuestion
from tenderscout.facts import (
    Observation,
    Quote,
    SourceKind,
    confirm,
    email_section,
    save_facts,
)
from tests.facts.tenders import (
    T05_ADDENDUM,
    T05_COVER,
    T14_COVER,
    T14_INVITATION,
    T15_COVER,
    T15_INVITATION,
    T17_INVITATION,
    T17_TDS,
    Stated,
    TenderInTest,
)

pytestmark = [pytest.mark.fr("FR-072"), pytest.mark.django_db]
K = SourceKind
OPEN_TENDER = "Open tender (national or international; may be AGPO-reserved)"


@pytest.mark.parametrize(
    ("cover", "invitation", "method"),
    [
        (T14_COVER, T14_INVITATION, "Direct procurement"),
        (T15_COVER, T15_INVITATION, "Request for Quotation"),
    ],
    ids=["T14", "T15"],
)
def test_method_conflicts_appear_with_both_citations(
    cover: Stated, invitation: Stated, method: str
) -> None:
    tender = TenderInTest()
    save_facts(tender.id, [tender.seen(cover), tender.seen(invitation)])
    section = email_section(tender.id)
    [conflict] = section.conflicts
    assert conflict.label == "procurement method"
    shown = [(v.text, v.source, v.page, v.snippet, v.chosen) for v in conflict.values]
    assert shown == [
        (method, "e-GP cover page", 1, cover.snippet, True),
        (OPEN_TENDER, "invitation to tender", 1, invitation.snippet, False),
    ]
    assert [v.document for v in conflict.values] == [
        tender.documents[s.text].title for s in (cover, invitation)
    ]
    text = section.as_text()
    assert cover.snippet in text
    assert invitation.snippet in text
    question = OpenQuestion.objects.get(tender=tender.row, fact_key="method")
    assert (question.kind, question.status) == ("CONFLICT", "OPEN")
    assert question.question == (
        f"Which procurement method applies: {method} (e-GP cover page, p. 1) or "
        f"{OPEN_TENDER} (invitation to tender, p. 1)?"
    )


def test_conflicts_and_gaps_are_questions_in_the_email_and_nothing_is_sent(
    fake_llm: Any,
) -> None:
    tender = TenderInTest()
    blank = tender.quote("tds", "PASS MARK [INSERT POINTS]", page=12)
    later = tender.quote("tds", "LIQUIDATED DAMAGES AS PER CONTRACT", page=44)
    save_facts(
        tender.id,
        [
            tender.seen(T17_TDS),
            tender.seen(T17_INVITATION),
            Observation("passmark", K.TDS, words="[INSERT POINTS]", quote=blank),
            Observation("delay_damages", K.TDS, words="AS PER CONTRACT", quote=later),
            Observation("budget", K.PORTAL_NOTICE),  # looked for, not there
            Observation("pre_bid_meeting_at", K.PORTAL_NOTICE, words="N/A"),
        ],
    )
    questions = [
        "Which closing date and time applies: 23 December 2026 11:00 (tender data sheet,"
        " p. 56) or 17 December 2026 11:00 (invitation to tender, p. 1)?",
        "The documents do not state the budget. What is it?",
        "The documents leave the delay damages to the contract (tender data sheet, p. 44)."
        " Can this be stated before the closing date?",
        "The documents leave the pass mark blank (tender data sheet, p. 12). What is it?",
    ]
    section = email_section(tender.id)
    assert section.questions == questions
    text = section.as_text()
    assert all(question in text for question in questions)
    assert "The bot does not send them" in text
    assert mail.outbox == []
    assert not Notification.objects.exists()
    assert not LlmTask.objects.exists()
    assert fake_llm.calls == []


def test_a_value_and_not_applicable_are_a_conflict_and_the_value_is_chosen() -> None:
    tender = TenderInTest()
    key = "pre_bid_meeting_at"
    meeting = tender.quote("invitation", "A pre-bid meeting on 3 December 2026")
    none = Quote(tender.document("form").pk, "Pre-tender meeting | N/A", sheet="Form")
    save_facts(
        tender.id,
        [
            tender.seen(T17_TDS),
            Observation(key, K.TDS, words="N/A", quote=none),
            Observation(key, K.INVITATION, "2026-12-03", quote=meeting),
        ],
    )
    assert tender.chosen(key).source_kind == "INVITATION"
    assert tender.questions() == [
        "Which date of the pre-bid meeting applies: 3 December 2026 (invitation to"
        " tender, p. 1) or not applicable (tender data sheet, sheet Form)?"
    ]


def test_a_value_whose_words_were_not_found_is_marked() -> None:
    tender = TenderInTest()
    seen = tender.seen(T17_INVITATION)
    tender.documents["Document_by_PE_"].docchunk_set.all().delete()
    save_facts(tender.id, [tender.seen(T17_TDS), seen])
    [conflict] = email_section(tender.id).conflicts
    assert [v.verified for v in conflict.values] == [True, False]
    assert "words not found on that page: check" in email_section(tender.id).as_text()


def test_a_tender_without_conflicts_or_gaps_has_an_empty_section() -> None:
    tender = TenderInTest()
    save_facts(tender.id, [tender.seen(T17_TDS)])
    section = email_section(tender.id)
    assert (section.conflicts, section.questions, section.as_text()) == ([], [], "")


def test_a_missing_closing_date_is_always_asked() -> None:
    tender = TenderInTest()
    save_facts(tender.id, [])
    question = OpenQuestion.objects.get()
    assert (question.kind, question.fact_key) == ("MISSING", "closing_at")
    assert question.question == (
        "The documents do not state the closing date and time. What is it?"
    )


def test_documents_that_refer_to_the_notice_are_a_gap_until_it_is_read() -> None:
    tender = TenderInTest()
    words = "as indicated in the tender notice"
    quote = tender.quote("tds", f"Questions {words}")
    key = "clarification_deadline"
    save_facts(
        tender.id,
        [tender.seen(T17_TDS), Observation(key, K.TDS, words=words, quote=quote)],
    )
    assert tender.questions() == [
        "The documents refer to the notice for the clarification deadline"
        " (tender data sheet, p. 1). What is it?"
    ]
    save_facts(tender.id, [Observation(key, K.PORTAL_NOTICE, "2026-12-14T11:00")])
    assert tender.questions() == []


def test_a_conflict_in_one_lot_names_the_lot() -> None:
    tender = TenderInTest()
    quote = tender.quote("tds", "VALIDITY LOT 2: 90 DAYS")
    key = "bid_validity_days"
    save_facts(
        tender.id,
        [
            tender.seen(T17_TDS),
            Observation(key, K.PORTAL_NOTICE, 120, lot_no="2"),
            Observation(key, K.TDS, 90, quote=quote, lot_no="2"),
            Observation(key, K.TDS, 60, quote=quote, lot_no="1"),
        ],
    )
    [question] = tender.questions()
    assert question == (
        "Lot 2: Which bid validity in days applies: 120 (portal notice) or"
        " 90 (tender data sheet, p. 1)?"
    )
    [conflict] = email_section(tender.id).conflicts
    assert conflict.label == "Lot 2: bid validity in days"


def test_an_answer_closes_the_question() -> None:
    tender = TenderInTest()
    save_facts(tender.id, [tender.seen(T17_TDS), tender.seen(T17_INVITATION)])
    [question] = tender.questions()
    confirm(tender.fact(K.TDS).pk, by="Bid Manager")
    assert tender.questions() == []
    assert tender.questions("ANSWERED") == [question]
    assert email_section(tender.id).conflicts == []


def test_an_addendum_answers_the_question() -> None:
    tender = TenderInTest()
    quote = tender.quote("tds", "Closing on 12 December 2026")
    other = Observation("closing_at", K.TDS, "2026-12-12", quote=quote)
    save_facts(tender.id, [tender.seen(T05_COVER), other])
    assert len(tender.questions()) == 1
    save_facts(tender.id, [tender.seen(T05_ADDENDUM)])
    assert tender.questions() == []
    assert len(tender.questions("ANSWERED")) == 1


def test_processing_again_keeps_what_a_person_did_with_a_question() -> None:
    tender = TenderInTest()
    seen = [tender.seen(T17_TDS), tender.seen(T17_INVITATION)]
    save_facts(tender.id, seen)
    for status in ("ASKED", "DROPPED"):
        OpenQuestion.objects.update(status=status)
        save_facts(tender.id, seen)
        assert OpenQuestion.objects.get().status == status


def test_a_question_follows_a_conflict_that_grows_and_returns() -> None:
    tender = TenderInTest()
    save_facts(tender.id, [tender.seen(T17_TDS), tender.seen(T17_INVITATION)])
    third = Observation("closing_at", K.PORTAL_NOTICE, "2026-12-20T11:00:00+03:00")
    save_facts(tender.id, [third])
    question = OpenQuestion.objects.get()  # the same row, with the third value
    assert question.question.count("December 2026") == 3

    # It was asked; then the portal's notice agrees with the data sheet, and then not.
    OpenQuestion.objects.update(status="ASKED")
    agrees = Observation("closing_at", K.PORTAL_NOTICE, T17_TDS.value)
    save_facts(tender.id, [agrees])
    assert tender.questions("ANSWERED") == [question.question]
    assert len(tender.questions()) == 1
    save_facts(tender.id, [third])
    assert tender.questions() == [question.question]


def test_questions_of_other_parts_are_left_alone() -> None:
    tender = TenderInTest()
    OpenQuestion.objects.create(
        tender=tender.row, kind="AMBIGUOUS", question="Is a joint venture allowed?"
    )
    save_facts(tender.id, [tender.seen(T17_TDS)])
    assert tender.questions() == ["Is a joint venture allowed?"]
