"""§7.1: facts keep every value and source with one chosen per tender, lot and key; source
citations point at exactly one item; lots, evaluation tables and known templates."""

from __future__ import annotations

from typing import Any

import pytest
from django.db import IntegrityError, connection, transaction

from tests.db.factories import (
    SHA_A,
    check_foreign_keys_now,
    make_document,
    make_fact,
    make_requirement,
    make_tender,
    model,
)

pytestmark = [pytest.mark.fr("FR-002"), pytest.mark.django_db]


def _rejected(create: Any) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        create()
        check_foreign_keys_now()


def test_section_7_1_tables_exist() -> None:
    tables = set(connection.introspection.table_names())
    assert {
        "tender_fact",
        "source_citation",
        "open_question",
        "tender_lot",
        "evaluation_table",
        "evaluation_criterion",
        "known_template",
    } <= tables


def test_only_one_chosen_value_per_tender_lot_and_key() -> None:
    tender = make_tender()
    make_fact(tender, is_chosen=True, value="2027-01-20T11:00:00+03:00")
    _rejected(lambda: make_fact(tender, is_chosen=True, source_kind="ADDENDUM"))


def test_many_unchosen_values_and_other_lots_and_keys_are_kept() -> None:
    tender = make_tender()
    make_fact(tender, is_chosen=True)
    make_fact(tender, source_kind="ADDENDUM", precedence=1)  # a conflicting value
    make_fact(tender, source_kind="INVITATION", precedence=4)
    make_fact(tender, lot_no="1", is_chosen=True)
    make_fact(tender, key="method", is_chosen=True)
    make_fact(make_tender(), is_chosen=True)
    assert model("TenderFact").objects.count() == 6
    assert model("TenderFact").objects.get(source_kind="ADDENDUM").lot_no == "ALL"


def test_one_chosen_fact_is_a_partial_unique_index() -> None:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT indexdef FROM pg_indexes WHERE indexname = 'one_chosen_fact'"
        )
        row = cursor.fetchone()
    assert row is not None
    assert "UNIQUE" in row[0]
    assert "(tender_id, lot_no, key) WHERE is_chosen" in row[0]


def test_fact_state_is_checked() -> None:
    _rejected(lambda: make_fact(make_tender(), state="GUESSED"))


def test_source_citation_points_at_exactly_one_item() -> None:
    tender = make_tender()
    document, fact = make_document(tender), make_fact(tender)
    requirement = make_requirement(tender)
    citation = model("SourceCitation")
    common = {
        "document": document,
        "page": 4,
        "snippet": "Closing date",
        "match": "EXACT",
    }
    citation.objects.create(fact=fact, **common)
    citation.objects.create(requirement=requirement, **common)
    _rejected(lambda: citation.objects.create(**common))
    _rejected(
        lambda: citation.objects.create(fact=fact, requirement=requirement, **common)
    )
    _rejected(
        lambda: citation.objects.create(fact=fact, **(common | {"match": "SORT_OF"}))
    )


def test_source_citation_can_cite_an_evaluation_criterion() -> None:
    tender = make_tender()
    table = model("EvaluationTable").objects.create(
        tender=tender,
        marks_total=50,
        score_total=100,
        pass_basis="SCORE",
        score_role="GATE",
    )
    criterion = model("EvaluationCriterion").objects.create(
        table=table, code="TR1", criterion="Similar projects", max_marks=10
    )
    model("SourceCitation").objects.create(
        criterion=criterion, document=make_document(tender), snippet="TR1", match="NEAR"
    )
    _rejected(
        lambda: model("SourceCitation").objects.create(
            criterion_id=987_654, document=make_document(tender, sha256="c" * 64),
            snippet="x", match="NEAR",
        )
    )  # fmt: skip


def test_evaluation_table_checks() -> None:
    tender = make_tender()
    table = model("EvaluationTable")
    _rejected(lambda: table.objects.create(tender=tender, pass_basis="VIBES"))
    _rejected(lambda: table.objects.create(tender=tender, score_role="DECIDES"))


def test_lot_key_is_tender_and_lot_number() -> None:
    tender = make_tender()
    lot = model("TenderLot")
    lot.objects.create(tender=tender, lot_no="1", title="Lot 1: ERP")
    lot.objects.create(tender=tender, lot_no="2", title="Lot 2: Support")
    _rejected(lambda: lot.objects.create(tender=tender, lot_no="1", title="Again"))


def test_known_template_sha256_is_unique() -> None:
    template = model("KnownTemplate")
    template.objects.create(sha256=SHA_A, name="SD1 and SD2 self-declaration forms")
    _rejected(lambda: template.objects.create(sha256=SHA_A, name="Same file"))


def test_open_question_defaults_to_open() -> None:
    question = model("OpenQuestion").objects.create(
        tender=make_tender(), kind="CONFLICT", question="Which closing date applies?"
    )
    assert model("OpenQuestion").objects.get(pk=question.pk).status == "OPEN"
