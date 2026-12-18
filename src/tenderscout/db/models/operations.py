"""Workflow and audit (§7): notifications, bundles, channel references, crawl runs and the
audit log; and Claude tasks with checkpoints (§5.4.1)."""

from __future__ import annotations

from django.db import models

from tenderscout.db.append_only import AppendOnly
from tenderscout.db.choices import LLM_TASK_STATUSES, check_in, unique
from tenderscout.db.models._columns import (
    Row,
    bigint,
    fk,
    integer,
    jsonb,
    numeric,
    pk_fk,
    private_jsonb,
    sha256,
    text,
    timestamptz,
)


class Notification(Row):
    tender_id = bigint()  # no foreign key in §7: kept even if the tender row goes
    channel = text()
    recipient = text()
    template = text()
    payload = private_jsonb()  # register alerts are sealed
    provider_message_id = text()
    status = text()
    sent_at = timestamptz()
    error = text()

    class Meta:
        db_table = "notification"


class TenderBundle(Row):
    tender = fk("tenderscout.Tender", cascade=True)
    version = integer(required=True)
    portal_docs_zip_key = text()
    bundle_zip_key = text()
    draft_key = text()
    requirements_xlsx_key = text()
    created_at = timestamptz(now=True)

    class Meta:
        db_table = "tender_bundle"
        constraints = [unique("tender_bundle", "tender", "version")]


class TenderChannelRef(Row):
    """Where the tender lives in each channel."""

    tender = pk_fk("tenderscout.Tender", cascade=True)
    telegram_chat_id = bigint()
    telegram_topic_id = bigint()
    email_thread_message_id = text()  # first email's Message-ID, for threading updates

    class Meta:
        db_table = "tender_channel_ref"


class CrawlRun(Row):
    portal = text()
    mode = text()
    started_at = timestamptz()
    finished_at = timestamptz()
    status = text()
    pages_visited = integer()
    tenders_seen = integer()
    tenders_new = integer()
    docs_downloaded = integer()
    errors = integer()
    har_storage_key = text()
    notes = text()

    class Meta:
        db_table = "crawl_run"


class AuditLog(AppendOnly, Row):
    """Who did what, to what and when (§16). Written by tenderscout.audit; append-only."""

    at = timestamptz(now=True)
    actor = text()
    action = text()
    entity = text()
    entity_id = text()
    details = private_jsonb()  # old and new values of our registers are sealed

    class Meta:
        db_table = "audit_log"


class LlmTask(Row):
    """One Claude task; survives usage limits and restarts (§5.4.1)."""

    tender = fk("tenderscout.Tender")
    kind = (
        text()
    )  # CLASSIFY, EXTRACT, MISSED_ITEMS, METHOD, SUBMISSION, MATCH, SCORE, ...
    priority = integer()  # lower = earlier
    input_ref = jsonb()  # chunk ids, document ids, parameters: no full text duplicated
    input_hash = sha256()  # same input -> re-use result
    model = text()
    status = text()
    attempts = integer(default=0)
    # WAITING_LIMIT: the reset time. PENDING: not before this. RUNNING: end of the lease.
    resume_after = timestamptz()
    output = jsonb()
    tokens_in = integer()
    tokens_out = integer()
    cost_usd = numeric(10, 4)
    error = text()
    created_at = timestamptz(now=True)
    finished_at = timestamptz()

    class Meta:
        db_table = "llm_task"
        constraints = [
            check_in("llm_task", "status", LLM_TASK_STATUSES),
            unique("llm_task", "input_hash"),  # one row per input (ADR 0012)
        ]
        indexes = [
            models.Index(
                fields=["status", "priority", "resume_after"],
                name="llm_task_status_priority_idx",
            )
        ]
