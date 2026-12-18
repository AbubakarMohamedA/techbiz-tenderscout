"""How we stand on a tender: eligibility and requirement matches (§7), the Estimated Score
(§11.9), method checklists and per-tender differences (§15.10), and decisions (§7)."""

from __future__ import annotations

from django.db import models

from tenderscout.db.choices import (
    CHECKLIST_TIERS,
    DECISIONS,
    DIFF_TYPES,
    MANDATORY_STATUSES,
    MATCH_STATUSES,
    METHOD_CODES,
    VERDICTS,
    check_in,
)
from tenderscout.db.models._columns import (
    Row,
    bigint_array,
    encrypted,
    fk,
    integer,
    jsonb,
    numeric,
    text,
    timestamptz,
)
from tenderscout.db.private import sealed_check


class EligibilityAssessment(Row):
    tender = fk("tenderscout.Tender", cascade=True)
    run_at = timestamptz(now=True)
    verdict = text()
    fit_score = numeric(5, 2)  # 0-100
    mandatory_met = integer()
    mandatory_total = integer()
    technical_est_score = numeric(6, 2)
    summary = encrypted(text())
    lot = text(default="ALL")  # §10.6
    model_version = text()

    class Meta:
        db_table = "eligibility_assessment"
        constraints = [check_in("eligibility_assessment", "verdict", VERDICTS)]


class RequirementMatch(Row):
    assessment = fk("tenderscout.EligibilityAssessment", cascade=True)
    requirement = fk("tenderscout.Requirement")
    # With the key beside it, the status would give away the register.
    status = encrypted(text(), allowed=MATCH_STATUSES)
    evidence_compliance_key = fk(
        "tenderscout.ComplianceItem", db_column="evidence_compliance_key"
    )
    evidence_project = fk("tenderscout.PortfolioProject")
    evidence_asset_ids = bigint_array()
    explanation = encrypted(text())
    confidence = numeric(4, 3)

    class Meta:
        db_table = "requirement_match"
        constraints = [sealed_check("requirement_match", "status")]


class TenderScore(Row):
    """Estimated Score out of 100 (§11.9); one row per computation and lot."""

    pk = models.CompositePrimaryKey("tender_id", "computed_at", "lot")
    tender = fk("tenderscout.Tender", cascade=True, required=True)
    computed_at = timestamptz(required=True, now=True)
    lot = text(required=True, default="ALL")
    mandatory_status = text()
    mandatory_met = integer()
    mandatory_total = integer()
    technical_estimate = numeric(5, 2)  # out of 100
    certain_points = numeric(6, 2)
    assumed_points = numeric(6, 2)
    waiting_points = numeric(6, 2)
    pass_mark = numeric(5, 2)
    basis = text()  # TENDER_TABLE, YES_NO_SHARE, TYPICAL_SCHEME
    breakdown = encrypted(jsonb())  # per criterion: max, ours, type, citation_id
    # §7.1 additions (FR-030, FR-073)
    score_role = text()
    at_risk_criteria = integer()
    pass_basis = text()

    class Meta:
        db_table = "tender_score"
        constraints = [check_in("tender_score", "mandatory_status", MANDATORY_STATUSES)]


class MethodChecklistItem(Row):
    """One item of the standard checklist of a procurement method (§15.10.1)."""

    pk = models.CompositePrimaryKey("method", "version", "item_key_id")
    method = text(required=True)
    version = integer(required=True)
    item_key = fk("tenderscout.ComplianceItem", required=True, db_column="item_key")
    stage = text()
    level = text()
    tier = text()
    standard_wording = text()
    usual_threshold = jsonb()
    frequency_count = integer()
    sample_size = integer()
    example_citation_ids = bigint_array()  # source_citation ids of the learned examples

    class Meta:
        db_table = "method_checklist_item"
        constraints = [check_in("method_checklist_item", "tier", CHECKLIST_TIERS)]


class MethodChecklistVersion(Row):
    """What one version of a method's checklist was counted from, and per item what
    `method_checklist_item` has no column for (ADR 0019). Not in the blueprint."""

    pk = models.CompositePrimaryKey("method", "version")
    method = text(required=True)
    version = integer(required=True)
    created_at = timestamptz(required=True, now=True)
    sample_count = integer(required=True)  # tenders of the 21-tender sample
    sample_checked = integer(required=True)  # of these, checked by a person (§8.3.3)
    learned_count = integer(required=True)
    learned_checked = integer(required=True)
    catalogue_version = integer()  # the Compliance Catalogue version of the same run
    questions = jsonb()  # item key -> the true/false question about us (§15.10.2)
    examples = (
        jsonb()
    )  # item key -> 2 to 3 of {"tender", "document", "page", "requirement_id"}

    class Meta:
        db_table = "method_checklist_version"
        constraints = [check_in("method_checklist_version", "method", METHOD_CODES)]


class TenderChecklistDiff(Row):
    """What is new, not required or changed in a tender against its checklist (§15.10.3)."""

    pk = models.CompositePrimaryKey("tender_id", "item_key", "diff_type")
    tender = fk("tenderscout.Tender", cascade=True, required=True)
    item_key = text(required=True)
    diff_type = text(required=True)
    detail = text()
    citation = fk("tenderscout.Citation")
    checklist_version = integer()

    class Meta:
        db_table = "tender_checklist_diff"
        constraints = [check_in("tender_checklist_diff", "diff_type", DIFF_TYPES)]


class TenderDecision(Row):
    tender = fk("tenderscout.Tender")
    decision = text()
    reason = text()
    decided_by = text()  # a person, or 'AUTO' for automatic Watch (§11.8)
    decided_at = timestamptz(now=True)

    class Meta:
        db_table = "tender_decision"
        constraints = [check_in("tender_decision", "decision", DECISIONS)]
