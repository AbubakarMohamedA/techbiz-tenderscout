"""Whether the night is over (§14.7): both portals were read, and every tender was told to
everybody or failed for good. It is read from the database (ADR 0040)."""

from __future__ import annotations

import datetime as dt
from enum import StrEnum

from django.conf import settings
from django.utils import timezone

from tenderscout.db.models import CrawlRun, Notification
from tenderscout.notify.delivery import (
    CHANNEL,
    FAILURES,
    TELEGRAM,
    TENDER,
    Key,
    is_over,
    is_settled,
)
from tenderscout.notify.tender_email import receivers_of
from tenderscout.packs.bundle import pack_version
from tenderscout.scheduling.runs import RunMode, RunStatus
from tenderscout.telegram.alert import ALERT

PORTALS = {"PPIP": "PPIP", "EGP": "e-GP"}


class Progress(StrEnum):
    PROCESSING = "PROCESSING"
    FAILED = "FAILED"  # somebody will not get its message; the owner was told
    DONE = "DONE"


def midnight(day: dt.date) -> dt.datetime:
    return dt.datetime.combine(day, dt.time(), timezone.get_default_timezone())


def is_past_cutoff(now: dt.datetime) -> bool:
    cutoff: dt.time = settings.TENDERSCOUT_ENV.pipeline.deadline_board_cutoff
    return timezone.localtime(now).time() >= cutoff


def portals_are_read(night: dt.date) -> bool:
    """Each one at least once since midnight, and none is being read now."""
    done = [_statuses(portal, night) for portal in _portals()]
    return all(RunStatus.SUCCEEDED in s and RunStatus.RUNNING not in s for s in done)


def unread_portals(night: dt.date) -> list[str]:
    """What the board says in red about the portals that nobody could read (§8.5)."""
    lines = []
    for portal in _portals():
        statuses = _statuses(portal, night)
        if RunStatus.SUCCEEDED in statuses:
            continue
        if RunStatus.RUNNING in statuses:
            lines.append(f"{PORTALS[portal]} is still being read.")
        else:
            lines.append(
                f"{PORTALS[portal]} could not be read tonight: check the portal yourself."
            )
    return lines


def progress(tender_id: int, verdict: str | None) -> Progress:
    """How far the tender's present version is, over every channel that is on."""
    version = pack_version(tender_id)
    channels = settings.TENDERSCOUT_ENV.notify.channels
    states = {
        _channel(channel, tender_id, version, verdict)
        for channel in (CHANNEL, TELEGRAM)
        if channel in channels
    }
    for state in (Progress.PROCESSING, Progress.FAILED):
        if state in states:
            return state
    return Progress.DONE


def _channel(
    channel: str, tender_id: int, version: int, verdict: str | None
) -> Progress:
    not_made = Notification.objects.filter(
        tender_id=tender_id,
        template=FAILURES[channel],
        payload__pack_version=version,
    )
    if not_made.exists():
        return Progress.FAILED
    if verdict is None:
        return Progress.PROCESSING
    if channel == TELEGRAM:
        keys = [Key.for_owner(tender_id, version, ALERT)]
    else:
        to = receivers_of(tender_id, verdict)
        keys = [Key.of(tender_id, version, TENDER, address) for address in to]
    if not all(is_over(key) for key in keys):
        return Progress.PROCESSING
    return Progress.DONE if all(is_settled(key) for key in keys) else Progress.FAILED


def _portals() -> list[str]:
    return [
        portal
        for portal in PORTALS
        if portal != "EGP" or settings.TENDERSCOUT_ENV.crawl.egp_enabled
    ]


def _statuses(portal: str, night: dt.date) -> set[str | None]:
    runs = CrawlRun.objects.filter(
        portal=portal,
        mode__in=[RunMode.MAIN, RunMode.CATCH_UP],
        started_at__gte=midnight(night),
    )
    return set(runs.values_list("status", flat=True))
