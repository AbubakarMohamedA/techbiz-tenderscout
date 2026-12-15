"""Scheduled processing jobs (§8.1). Placeholders: the FR named in the log line builds the job."""

from __future__ import annotations

import logging

from celery import shared_task

from common.logging import log_event

logger = logging.getLogger("tenderscout.tasks")


@shared_task(name="process.portfolio_reindex")
def portfolio_reindex() -> None:
    """Portfolio re-index and Compliance Register expiry check."""
    log_event(logger, "task.not_built", code="FR-026, FR-050")
