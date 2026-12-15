"""What is read from the documents: requirements and dated events (§7), facts with their sources,
open questions, evaluation tables and known templates (§7.1), and draft citations (§7)."""

from __future__ import annotations

from django.db import models
from django.db.models import F, Func
from django.db.models.lookups import Exact

from tenderscout.db.choices import (
    CITATION_MATCHES,
    FACT_STATES,
    PASS_BASES,
    REQUIREMENT_STAGES,
    SCORE_ROLES,
    check_in,
    unique,
)
from tenderscout.db.models._columns import (
    Row,
    boolean,
    fk,
    integer,
    jsonb,
    numeric,
    sha256,
    smallint,
    text,
    timestamptz,
)

_text = text  # inside classes with a `text` column, the name `text` is that column


class Requirement(Row):
    tender = fk("tenderscout.Tender", cascade=True)
    stage = text(required=True)
    code = text()  # e.g. MR1, TR3.2 as numbered in the tender
    requirement_type = text()  # §10.3 taxonomy
    text = text(required=True)
    normalised = jsonb()  # e.g. {"min_years":5,"min_value_kes":10000000,"count":3}
    max_score = numeric(6, 2)
    is_pass_fail = boolean()
    source_document = fk("tenderscout.Document", db_column="source_document")
    source_page = integer()
    source_snippet = _text()
    confidence = numeric(4, 3)
    lot_no = _text(default="ALL")  # §10.6

    class Meta:
        db_table = "requirement"
        constraints = [check_in("requirement", "stage", REQUIREMENT_STAGES)]


class TenderFact(Row):
    """One value of one key fact from one source; one of them is chosen (§7.1)."""

    tender = fk("tenderscout.Tender", cascade=True, required=True)
    lot_no = text(required=True, default="ALL")
    key = text(required=True)  # closing_at, method, tender_security_amount, ...
    value = jsonb()
    state = text(required=True)
    source_kind = text(required=True)  # ADDENDUM, PORTAL_NOTICE, EGP_COVER, TDS, ...
    precedence = smallint(required=True)  # 1 = strongest
    is_chosen = boolean(required=True, default=False)
    decided_by = text()  # rule name or person
    created_at = timestamptz(required=True, now=True)

    class Meta:
        db_table = "tender_fact"
        constraints = [
            check_in("tender_fact", "state", FACT_STATES),
            models.UniqueConstraint(
                fields=["tender", "lot_no", "key"],
                condition=models.Q(is_chosen=True),
                name="one_chosen_fact",
            ),
        ]


class SourceCitation(Row):
    """Where a requirement, fact or criterion was read. Not the draft `Citation` (§7.1)."""

    requirement = fk("tenderscout.Requirement", cascade=True)
    fact = fk("tenderscout.TenderFact", cascade=True)
    criterion = fk("tenderscout.EvaluationCriterion", cascade=True)
    document = fk("tenderscout.Document", required=True)
    page = integer()  # PDF page; null for spreadsheets
    sheet = text()
    snippet = text(required=True)
    match = text(required=True)

    class Meta:
        db_table = "source_citation"
        constraints = [
            check_in("source_citation", "match", CITATION_MATCHES),
            models.CheckConstraint(
                condition=Exact(
                    Func(
                        F("requirement"),
                        F("fact"),
                        F("criterion"),
                        function="num_nonnulls",
                        output_field=models.IntegerField(),
                    ),
                    1,
                ),
                name="source_citation_check",
            ),
        ]


class OpenQuestion(Row):
    tender = fk("tenderscout.Tender", cascade=True, required=True)
    kind = text(required=True)  # CONFLICT, MISSING, AMBIGUOUS
    question = text(required=True)
    fact_key = text()
    status = text(required=True, default="OPEN")  # OPEN, ASKED, ANSWERED, DROPPED

    class Meta:
        db_table = "open_question"


class EvaluationTable(Row):
    tender = fk("tenderscout.Tender", cascade=True, required=True)
    lot_no = text(required=True, default="ALL")
    component = text()
    marks_total = numeric(8, 2)
    score_total = numeric(8, 2)
    pass_value = numeric(8, 2)
    pass_basis = text()
    score_role = text()
    weight_technical = numeric(5, 4)
    weight_financial = numeric(5, 4)

    class Meta:
        db_table = "evaluation_table"
        constraints = [
            check_in("evaluation_table", "pass_basis", PASS_BASES),
            check_in("evaluation_table", "score_role", SCORE_ROLES),
        ]


class EvaluationCriterion(Row):
    table = fk("tenderscout.EvaluationTable", cascade=True, required=True)
    code = text()
    criterion = text(required=True)
    max_marks = numeric(8, 2)
    min_score = numeric(8, 2)
    bands = jsonb()  # [{"if":"3+ projects","marks":10}]
    is_objective = boolean()
    requirement = fk("tenderscout.Requirement")

    class Meta:
        db_table = "evaluation_criterion"


class KnownTemplate(Row):
    sha256 = sha256()
    name = text(required=True)
    doc_family = text()
    reviewed_by = text()
    result = jsonb()  # reviewed requirements and form fields

    class Meta:
        db_table = "known_template"
        constraints = [unique("known_template", "sha256")]


class Citation(Row):
    """A citation in a draft (§13.5). Facts and requirements use `SourceCitation`."""

    tender = fk("tenderscout.Tender", cascade=True)
    draft_version = integer()
    anchor = text()  # e.g. "FR1" or "methodology.p3"
    document = fk("tenderscout.Document")
    source_label = text()  # "TD-2"
    pdf_page = integer()
    printed_page = text()
    clause = text()
    snippet = text()
    verified = boolean()
    match_score = numeric(4, 3)

    class Meta:
        db_table = "citation"


class TenderEvent(Row):
    """Dated events for reminders (§14.8)."""

    tender = fk("tenderscout.Tender", cascade=True)
    kind = text()  # CLARIFICATION_DEADLINE, PRE_BID, SITE_VISIT, CLOSING, OPENING, ...
    at = timestamptz()
    mandatory = boolean(default=False)
    location = text()
    source_citation = fk("tenderscout.Citation")

    class Meta:
        db_table = "tender_event"
