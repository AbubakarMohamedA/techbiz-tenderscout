"""`/promote <id>` (§9.1, §14.3): the owner sends a possible software tender through the full pipeline.
The Telegram bot (FR-043) passes the message's text and sends the reply."""

from __future__ import annotations

import re

from celery import current_app
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from kombu.exceptions import OperationalError

from tenderscout.classify.decisions import OPEN, choose
from tenderscout.db.models import Tender, TenderSource
from tenderscout.documents.handover import send_documents

FETCH_TASK = "crawl.fetch_tender"
USAGE = "Send /promote <id>, with the number shown next to the tender."
_COMMAND = re.compile(r"\s*(?:/promote\s+)?([0-9]+)\s*")
_MAX_ID = 2**63 - 1  # bigint


def promote(text: str, actor: str = "OWNER") -> str:
    """Carry out the command and return the reply."""
    found = _COMMAND.fullmatch(text)
    if found is None:
        return USAGE
    number = int(found[1])
    with transaction.atomic():
        rows = Tender.objects.select_for_update().filter(pk=min(number, _MAX_ID))
        tender = rows.first()
        if tender is None:
            return f"There is no tender {number}."
        closing = tender.closing_at
        if tender.status != OPEN or (closing and closing <= timezone.now()):
            return f"{tender.title} is closed or cancelled: nothing was started."
        if not choose(tender, actor=actor, reason="promoted"):
            return f"{tender.title} is already in the pipeline."
    send_documents(number)  # those that we have, for example given by hand
    return f"{tender.title} goes through the full pipeline. {_fetch(number)}"


def _fetch(tender_id: int) -> str:
    """Have its documents fetched now. The main run does it if that fails."""
    sources = TenderSource.objects.filter(tender_id=tender_id)
    portals = set(sources.values_list("portal", flat=True))
    if not settings.TENDERSCOUT_ENV.crawl.egp_enabled and portals == {"EGP"}:
        return "e-GP is switched off: its documents must be given by hand."
    try:
        current_app.send_task(FETCH_TASK, args=[tender_id])
    except OperationalError:
        return "Its documents are fetched in the next nightly run."
    return "Its documents are fetched now."
