"""The monthly refresh of the Compliance Catalogue (§15.5)."""

from __future__ import annotations

import logging

from celery import shared_task

from common.logging import log_event
from tenderscout.catalogue import refresh

logger = logging.getLogger("tenderscout.tasks")


@shared_task(name="catalogue.refresh")
def refresh_catalogue() -> None:
    version = refresh()
    log_event(logger, "catalogue.refreshed", count=version.learned_count)
