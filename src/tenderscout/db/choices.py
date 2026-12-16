"""The allowed values of every CHECK constraint in the blueprint's SQL, and helpers that name
constraints the way PostgreSQL names them for the blueprint's unnamed SQL (ADR 0007)."""

from __future__ import annotations

from collections.abc import Sequence

from django.db import models

from common.app_config_models import METHOD_CODES

PORTALS = ("EGP", "PPIP")
REQUIREMENT_STAGES = (
    "MANDATORY",
    "TECHNICAL",
    "FINANCIAL",
    "POST_QUALIFICATION",
    "OTHER",
)
VERDICTS = ("ELIGIBLE", "ELIGIBLE_WITH_GAPS", "NOT_ELIGIBLE", "NEEDS_REVIEW")
MATCH_STATUSES = ("MET", "PARTIAL", "NOT_MET", "UNKNOWN", "NOT_APPLICABLE")
STAGES_REACHED = ("MANDATORY", "TECHNICAL", "FINANCIAL", "AWARDED")
DECISIONS = ("PURSUE", "SKIP", "WATCH", "SUBMITTED")
TRAINING_STATUSES = ("QUEUED", "DOWNLOADED", "EXTRACTED", "DONE", "FAILED", "EXCLUDED")
REGISTRATION_STATUSES = (
    "NOT_REGISTERED", "CALL_OPEN", "APPLIED", "REGISTERED", "REJECTED", "EXPIRED",
)  # fmt: skip
LLM_TASK_STATUSES = ("PENDING", "RUNNING", "DONE", "FAILED", "WAITING_LIMIT")
PATTERN_SOURCES = ("TRAINING", "CLAUDE_CONFIRMED", "CORRECTION")
LINK_TYPES = ("EOI_TO_RFP", "READVERTISED", "SAME_TENDER_OTHER_PORTAL")
MANDATORY_STATUSES = ("PASS", "FAIL", "NOT_CONFIRMED")
LIBRARY_STATUSES = ("DRAFT", "APPROVED", "RETIRED")
CHECKLIST_TIERS = ("CORE", "COMMON")
DIFF_TYPES = ("NEW", "NOT_REQUIRED", "CHANGED")
FACT_STATES = (
    "STATED", "NOT_STATED", "TEMPLATE_BLANK", "DEFERRED_TO_CONTRACT", "NOT_APPLICABLE",
    "PORTAL_ONLY", "COMPUTED",
)  # fmt: skip
CITATION_MATCHES = ("EXACT", "NEAR", "NOT_FOUND")
PASS_BASES = ("MARKS", "SCORE", "ALL_ITEMS")
SCORE_ROLES = ("RANKS", "GATE")
CATALOGUE_LEVELS = ("FIRM", "INDIVIDUAL")
CATALOGUE_PRIORITIES = ("HIGH", "NORMAL")
ANSWER_PLACES = ("REGISTER", "STAFF", "PORTFOLIO", "PER_BID")

__all__ = ["METHOD_CODES", "check_in", "unique"]


def check_in(table: str, column: str, values: Sequence[str]) -> models.CheckConstraint:
    """`CHECK (column IN (...))`, named `<table>_<column>_check`; NULL passes, as in SQL."""
    return models.CheckConstraint(
        condition=models.Q(**{f"{column}__in": list(values)}),
        name=f"{table}_{column}_check",
    )


def unique(table: str, *fields: str) -> models.UniqueConstraint:
    """`UNIQUE (...)`, named `<table>_<columns>_key`. Foreign keys are given by field name."""
    columns = [f"{f}_id" if f in {"tender"} else f for f in fields]
    return models.UniqueConstraint(
        fields=list(fields), name=f"{table}_{'_'.join(columns)}_key"
    )
