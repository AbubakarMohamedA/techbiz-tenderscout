"""The monthly refresh of the Compliance Catalogue (§15.5) and of the Method Checklists built from
the same tenders (§15.10.1)."""

from __future__ import annotations

import logging

from celery import shared_task

from common.logging import log_event
from tenderscout import checklists
from tenderscout.catalogue import refresh

logger = logging.getLogger("tenderscout.tasks")


@shared_task(name="catalogue.refresh")
def refresh_catalogue() -> None:
    version = refresh()
    log_event(logger, "catalogue.refreshed", count=version.learned_count)
    methods = checklists.rebuild()
    log_event(logger, "checklists.rebuilt", count=len(methods))
