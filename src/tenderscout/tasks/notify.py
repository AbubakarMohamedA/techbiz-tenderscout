"""Scheduled messages to the team (§8.1). Placeholders: later FRs build the messages."""

from __future__ import annotations

import logging

from celery import shared_task

from common.logging import log_event

logger = logging.getLogger("tenderscout.tasks")


@shared_task(name="notify.reminders")
def reminders() -> None:
    """Closing and event reminders (§14.8)."""
    log_event(logger, "task.not_built", code="FR-045, FR-057")


@shared_task(name="notify.weekly_digest")
def weekly_digest() -> None:
    """Weekly digest: pipeline, deadlines, market statistics."""
    log_event(logger, "task.not_built", code="weekly digest")
