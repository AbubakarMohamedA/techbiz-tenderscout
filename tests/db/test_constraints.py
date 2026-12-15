"""Unique keys, foreign keys and CHECK constraints are enforced by PostgreSQL itself: the ORM
does not validate on save, so every failure below comes from the database."""

from __future__ import annotations

from typing import Any

import pytest
from django.db import IntegrityError, connection, transaction

from common.app_config_models import METHOD_CODES
from tests.db.factories import (
    SHA_A,
    SHA_B,
    check_foreign_keys_now,
    make_document,
    make_requirement,
    make_tender,
    model,
)

pytestmark = [pytest.mark.fr("FR-002"), pytest.mark.django_db]


def _rejected(create: Any) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        create()
        check_foreign_keys_now()


def _constraint_names(kind: str) -> set[str]:
    with connection.cursor() as cursor:
        cursor.execute("SELECT conname FROM pg_constraint WHERE contype = %s", [kind])
        return {row[0] for row in cursor.fetchall()}


# Unique keys ----------------------------------------------------------------------------


def test_tender_source_portal_and_portal_key_are_unique() -> None:
    source = model("TenderSource")
    tender = make_tender()
    source.objects.create(tender=tender, portal="EGP", portal_key="123")
    _rejected(
        lambda: source.objects.create(tender=tender, portal="EGP", portal_key="123")
    )
    source.objects.create(tender=tender, portal="PPIP", portal_key="123")


def test_document_portal_and_portal_doc_id_are_unique() -> None:
    tender = make_tender()
    make_document(tender, portal="EGP", portal_doc_id="d1", sha256=SHA_A)
    _rejected(
        lambda: make_document(tender, portal="EGP", portal_doc_id="d1", sha256=SHA_B)
    )


def test_document_tender_and_sha256_are_unique() -> None:
    tender, other = make_tender(), make_tender()
    make_document(tender, sha256=SHA_A)
    _rejected(lambda: make_document(tender, sha256=SHA_A))
    make_document(other, sha256=SHA_A)  # the same file in another tender is fine


def test_unique_keys_carry_the_postgresql_names_of_the_blueprint_sql() -> None:
    assert {
        "tender_source_portal_portal_key_key",
        "document_portal_portal_doc_id_key",
        "document_tender_id_sha256_key",
        "tender_bundle_tender_id_version_key",
        "procuring_entity_name_normalised_key",
        "portfolio_project_repo_full_name_key",
        "staff_profile_code_key",
        "known_template_sha256_key",
    } <= _constraint_names("u")


# Foreign keys ---------------------------------------------------------------------------


def test_foreign_keys_reject_rows_pointing_nowhere() -> None:
    _rejected(lambda: make_tender(pe_id=987_654))
    _rejected(
        lambda: model("TenderSource").objects.create(
            tender_id=987_654, portal="EGP", portal_key="1"
        )
    )
    _rejected(
        lambda: model("RequirementMatch").objects.create(
            evidence_compliance_key_id="NO_SUCH_ITEM"
        )
    )


def test_deleting_a_tender_cascades_where_the_blueprint_says_so() -> None:
    tender = make_tender()
    make_document(tender)
    model("TenderSource").objects.create(tender=tender, portal="PPIP", portal_key="o1")
    tender.delete()
    assert not model("Document").objects.exists()
    assert not model("TenderSource").objects.exists()


def test_deleting_a_tender_with_an_award_is_refused() -> None:
    tender = make_tender()
    model("Award").objects.create(tender=tender, supplier_name="A supplier")
    _rejected(tender.delete)


# CHECK constraints ----------------------------------------------------------------------

BAD_VALUES = [
    ("Tender", {"title": "t", "method_code": "RFB"}),
    ("TenderSource", {"portal": "TENDERS_KE", "portal_key": "1"}),
    ("Requirement", {"stage": "MAYBE", "text": "x"}),
    ("EligibilityAssessment", {"verdict": "PROBABLY"}),
    ("RequirementMatch", {"status": "SORT_OF"}),
    ("OurBidOutcome", {"stage_reached": "LOST"}),
    ("TenderDecision", {"decision": "LATER"}),
    ("PeRegistration", {"status": "PENDING"}),
    ("LlmTask", {"status": "STUCK"}),
    ("RequirementPattern", {"source": "GUESS"}),
    ("LibrarySection", {"status": "PUBLISHED"}),
]


@pytest.mark.parametrize(("name", "values"), BAD_VALUES, ids=[b[0] for b in BAD_VALUES])
def test_check_constraints_reject_unknown_values(
    name: str, values: dict[str, Any]
) -> None:
    _rejected(lambda: model(name).objects.create(**values))


def test_tender_link_and_training_record_checks() -> None:
    a, b = make_tender(), make_tender()
    _rejected(
        lambda: model("TenderLink").objects.create(
            from_tender=a, to_tender=b, link_type="COUSIN"
        )
    )
    _rejected(lambda: model("TrainingRecord").objects.create(tender=a, status="LOST"))


def test_every_method_code_of_section_9_7_is_accepted_and_null_is_allowed() -> None:
    for code in METHOD_CODES:
        make_tender(method_code=code)
    make_tender(method_code=None)
    assert model("Tender").objects.count() == len(METHOD_CODES) + 1


def test_check_constraints_carry_the_postgresql_names() -> None:
    assert {
        "tender_method_code_check",
        "tender_source_portal_check",
        "requirement_stage_check",
        "eligibility_assessment_verdict_check",
        "requirement_match_status_check",
        "our_bid_outcome_stage_reached_check",
        "tender_decision_decision_check",
        "training_record_status_check",
        "pe_registration_status_check",
        "llm_task_status_check",
        "requirement_pattern_source_check",
        "tender_link_link_type_check",
        "tender_score_mandatory_status_check",
        "library_section_status_check",
        "method_checklist_item_tier_check",
        "tender_checklist_diff_diff_type_check",
        "tender_fact_state_check",
        "source_citation_match_check",
        "source_citation_check",
        "evaluation_table_pass_basis_check",
        "evaluation_table_score_role_check",
    } <= _constraint_names("c")


def test_a_valid_row_passes_every_check() -> None:
    tender = make_tender(method_code="RFQ")
    make_requirement(tender)
    model("EligibilityAssessment").objects.create(tender=tender, verdict="ELIGIBLE")
    model("TenderDecision").objects.create(tender=tender, decision="WATCH")
    assert model("Tender").objects.get().status == "OPEN"  # DEFAULT 'OPEN'


def test_rows_have_a_readable_name() -> None:
    tender = make_tender()
    assert str(tender) == f"tender {tender.pk}"
