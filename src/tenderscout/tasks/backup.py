"""The nightly database backup (§16, ADR 0053). Beat sends it at `backup.cron` of settings.yaml."""

from __future__ import annotations

import logging

from celery import shared_task
from django.db import connection
from django.utils import timezone

from common.logging import log_event
from tenderscout.monitoring.alerts import BACKUP_FAILED, raise_alert
from tenderscout.ops import backup as ops

logger = logging.getLogger(__name__)


@shared_task(name="ops.backup")
def backup() -> None:
    """A failure is told to the owner and the System Admin once a day, and the task fails."""
    now = timezone.now()
    try:
        done = ops.nightly(ops.database_of(connection.settings_dict), now)
    except ops.BackupError as error:
        raise_alert(
            BACKUP_FAILED,
            {"text": f"⚠ Tonight's database backup failed: {error}. The older backups are kept;"
                     " the runbook says how to run one by hand (manage.py backup run)."},
            once=f"backup {now.date().isoformat()}",
        )  # fmt: skip
        log_event(logger, "backup.failed", level=logging.ERROR, reason=str(error))
        raise
    log_event(
        logger, "backup.done", count=len(done.report.tables), code=len(done.removed)
    )
