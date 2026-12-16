"""What a source says about a fact: its state, its strength, and what reading it again changes."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from tenderscout.audit import tender_history
from tenderscout.db.models import SourceCitation, Tender, TenderFact
from tenderscout.documents.packs import DocType, Origin
from tenderscout.facts import (
    Observation,
    Quote,
    SourceKind,
    confirm,
    precedence,
    save_facts,
    source_kind,
    state_of,
)
from tests.db.factories import make_document, make_tender
from tests.facts.tenders import T15_COVER, T15_INVITATION, TenderInTest

pytestmark = [pytest.mark.fr("FR-072"), pytest.mark.django_db]
K = SourceKind


@pytest.mark.parametrize(
    ("words", "state"),
    [
        ("[INSERT POINTS]", "TEMPLATE_BLANK"),
        ("......................... [insert: date]", "TEMPLATE_BLANK"),
        ("____________", "TEMPLATE_BLANK"),
        ("", "TEMPLATE_BLANK"),
        ("N/A", "NOT_APPLICABLE"),
        ("n.a.", "NOT_APPLICABLE"),
        ("NOT APPPLICABLE", "NOT_APPLICABLE"),
        ("Not applicable.", "NOT_APPLICABLE"),
        ("as per contract", "DEFERRED_TO_CONTRACT"),
        ("AS PRESCRIBED IN THE CONTRACT", "DEFERRED_TO_CONTRACT"),
        ("To be agreed in the contract", "DEFERRED_TO_CONTRACT"),
        ("the date specified in the tender notice", "PORTAL_ONLY"),
        ("180 DAYS", "STATED"),
        ("[Four (4)] days before the closing date", "STATED"),
        ("10% of the contract price as per contract", "STATED"),
        ("Not applicable to youth groups; others 2%", "STATED"),
        ("23 December 2026, as in the notice", "STATED"),
    ],
)
def test_words_that_are_not_a_value_get_their_state(words: str, state: str) -> None:
    assert state_of(words) == state


def test_a_blank_is_never_stored_as_the_number_a_reader_made_of_it() -> None:
    tender = TenderInTest()
    cells = {
        "passmark": "[INSERT POINTS]",
        "tender_security_amount": "N/A",
        "delay_damages_pct": "as per contract",
    }
    save_facts(
        tender.id,
        [
            Observation(key, K.TDS, 0, words, tender.quote("tds", f"{key} {words}"))
            for key, words in cells.items()
        ],
    )
    stored = {f.key: (f.state, f.value) for f in TenderFact.objects.all()}
    assert stored == {
        "passmark": ("TEMPLATE_BLANK", None),
        "tender_security_amount": ("NOT_APPLICABLE", None),
        "delay_damages_pct": ("DEFERRED_TO_CONTRACT", None),
    }


def test_the_order_of_the_sources_is_that_of_the_blueprint() -> None:
    def in_order(key: str, *kinds: SourceKind) -> bool:
        ranks = [precedence(key, kind) for kind in kinds]
        return ranks == sorted(set(ranks))

    assert in_order(
        "closing_at", K.ADDENDUM, K.PORTAL_NOTICE, K.TDS, K.INVITATION, K.TEMPLATE
    )
    for key in ("method", "reserved_group"):
        assert in_order(
            key, K.ADDENDUM, K.PORTAL_NOTICE, K.EGP_COVER, K.TDS, K.INVITATION, K.TEMPLATE
        )  # fmt: skip
    assert in_order(
        "passmark", K.ADDENDUM, K.MARK_SCORE, K.TECH_EVAL_FORM, K.TOR, K.SECTION_III
    )
    assert in_order("scope", K.ADDENDUM, K.TOR, K.SECTION_III, K.TEMPLATE)
    for key in ("closing_at", "method", "passmark", "scope", "warranty_months"):
        assert precedence(key, K.ADDENDUM) == 1
        assert max(K, key=lambda kind: precedence(key, kind)) is K.TEMPLATE


@pytest.mark.parametrize(
    ("values", "section", "page", "kind"),
    [
        ({"doc_type": DocType.ADDENDUM}, "Tender Data Sheet", 1, K.ADDENDUM),
        ({"doc_type": DocType.NOTICE}, None, 1, K.INVITATION),
        ({"doc_type": DocType.TOR}, None, 3, K.TOR),
        ({"form_id": "MARK_SCORE"}, "Form", None, K.MARK_SCORE),
        ({"form_id": "TECH_EVAL"}, "Form", None, K.TECH_EVAL_FORM),
        ({"origin": Origin.PPRA_TEMPLATE}, "Tender Data Sheet", 2, K.TEMPLATE),
        (
            {"origin": Origin.EGP_GENERATED, "doc_type": DocType.TENDER_DOCUMENT},
            None, 1, K.EGP_COVER,
        ),
        ({"doc_type": DocType.TENDER_DOCUMENT}, None, 1, K.TENDER_DOCUMENT),
        ({}, "Invitation to Tender", 2, K.INVITATION),
        ({}, "Tender Data Sheet", 56, K.TDS),
        ({}, "Evaluation and Qualification Criteria", 60, K.SECTION_III),
        ({}, "Terms of Reference", 70, K.TOR),
        ({}, "Special Conditions of Contract", 170, K.SCC),
        ({}, "Instructions to Tenderers", 12, K.TEMPLATE),
    ],
)  # fmt: skip
def test_the_place_in_the_documents_tells_the_source(
    values: dict[str, Any], section: str | None, page: int | None, kind: SourceKind
) -> None:
    document = make_document(make_tender(), **values)
    assert source_kind(document, section=section, page=page) == kind


def test_a_stated_value_is_preferred_to_a_stronger_source_without_one() -> None:
    tender = TenderInTest()
    blank = tender.quote("tds", "TENDER SECURITY OF [INSERT AMOUNT]")
    given = tender.quote("invitation", "a Tender Security of Kes 5,000,000.00")
    key = "tender_security_amount"
    save_facts(
        tender.id,
        [
            Observation(key, K.TDS, words="[INSERT AMOUNT]", quote=blank),
            Observation(key, K.INVITATION, 5_000_000, quote=given),
        ],
    )
    assert tender.chosen(key).source_kind == "INVITATION"
    assert not any("security" in question for question in tender.questions())
    row = Tender.objects.get(pk=tender.id)
    assert row.tender_security_amount == Decimal("5000000.00")


def test_the_pass_mark_is_copied_to_the_tender_only_if_it_is_one_number() -> None:
    tender = TenderInTest()
    quote = tender.quote("section", "The pass mark is 70 for lot A")
    for value, shown in ((70, Decimal("70.00")), ({"A": 70}, None), (5000, None)):
        save_facts(
            tender.id, [Observation("passmark", K.SECTION_III, value, quote=quote)]
        )
        assert Tender.objects.get(pk=tender.id).passmark == shown


def test_reading_the_same_again_changes_nothing() -> None:
    tender = TenderInTest()
    seen = [tender.seen(T15_COVER), tender.seen(T15_INVITATION)]
    save_facts(tender.id, seen)
    before = list(TenderFact.objects.order_by("id").values())
    cited = list(SourceCitation.objects.order_by("id").values())
    history = tender_history(tender.id).count()
    save_facts(tender.id, seen)
    assert list(TenderFact.objects.order_by("id").values()) == before
    assert list(SourceCitation.objects.order_by("id").values()) == cited
    assert tender_history(tender.id).count() == history


def test_a_new_reading_of_a_source_replaces_its_old_one() -> None:
    tender = TenderInTest()
    key = "bid_validity_days"
    quote = tender.quote("tds", "VALIDITY PERIOD SHALL BE 120 DAYS")
    portal = Observation(key, K.PORTAL_NOTICE, 90)
    save_facts(tender.id, [portal, Observation(key, K.TDS, 120, quote=quote)])
    save_facts(tender.id, [Observation(key, K.PORTAL_NOTICE, 120)])
    assert [(f.source_kind, f.value) for f in tender.facts(key)] == [
        ("PORTAL_NOTICE", 120),
        ("TDS", 120),
    ]
    last = tender_history(tender.id).last()
    assert last is not None
    assert last.details["chosen"] == {f"ALL {key}": {"old": 90, "new": 120}}


def test_one_value_in_two_places_is_one_fact_with_two_citations() -> None:
    tender = TenderInTest()
    places = [tender.quote("eoi", "closing 11 December 2026", page) for page in (1, 7)]
    save_facts(
        tender.id,
        [
            Observation("closing_at", K.INVITATION, "2026-12-11", quote=place)
            for place in places
        ],
    )
    [fact] = tender.facts()
    pages = fact.sourcecitation_set.order_by("id").values_list("page", flat=True)
    assert list(pages) == [1, 7]


def test_a_quote_read_from_another_page_replaces_the_citation() -> None:
    tender = TenderInTest()
    for page in (1, 7):
        place = tender.quote("eoi", "closing 11 December 2026", page)
        save_facts(
            tender.id,
            [Observation("closing_at", K.INVITATION, "2026-12-11", quote=place)],
        )
    [fact] = tender.facts()
    assert fact.sourcecitation_set.get().page == 7


def test_values_of_a_superseded_document_no_longer_count() -> None:
    tender = TenderInTest()
    key = "bid_validity_days"
    old = tender.quote("old tds", "VALIDITY 90 DAYS")
    save_facts(tender.id, [Observation(key, K.TDS, 90, quote=old)])
    new = tender.quote("new tds", "VALIDITY 120 DAYS")
    document = tender.documents["old tds"]
    document.superseded_by_id = new.document_id
    document.save()
    save_facts(tender.id, [Observation(key, K.TDS, 120, quote=new)])
    assert tender.chosen(key).value == 120
    assert len(tender.facts(key)) == 2
    assert not any("validity" in question for question in tender.questions())


@pytest.mark.parametrize(
    ("observation", "problem"),
    [
        ({"value": "soon"}, "closing_at"),
        ({"value": 20261223}, "closing_at"),
        ({"value": "2026-12-23", "source": K.TDS}, "quote"),
        ({"rule": "closing plus 3"}, "value"),
        ({"value": "2026-12-23", "key": " "}, "key"),
    ],
)
def test_an_observation_that_cannot_be_right_is_refused(
    observation: dict[str, Any], problem: str
) -> None:
    with pytest.raises(ValueError, match=problem):
        Observation(**({"key": "closing_at", "source": K.PORTAL_NOTICE} | observation))


def test_a_quote_needs_words_and_a_document_of_the_same_tender() -> None:
    with pytest.raises(ValueError, match="words"):
        Quote(1, " ")
    tender, other = TenderInTest(), TenderInTest()
    foreign = other.quote("tds", "VALIDITY 90 DAYS")
    seen = Observation("bid_validity_days", K.TDS, 90, quote=foreign)
    with pytest.raises(ValueError, match="another tender"):
        save_facts(tender.id, [seen])
    assert not TenderFact.objects.exists()


def test_a_gap_cannot_be_confirmed() -> None:
    tender = TenderInTest()
    quote = tender.quote("tds", "PASS MARK [INSERT POINTS]")
    seen = Observation("passmark", K.TDS, words="[INSERT POINTS]", quote=quote)
    save_facts(tender.id, [seen])
    with pytest.raises(ValueError, match="no value"):
        confirm(tender.chosen("passmark").pk, by="Bid Manager")
