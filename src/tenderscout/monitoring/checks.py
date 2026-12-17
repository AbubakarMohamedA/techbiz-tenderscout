"""Looks for the conditions of §17.2 that no job notices by itself. The others are raised where they
happen: in `portals.alerts`, `llm.alerts` and `alerts.topics_failed`.

`run_checks()` is called every five minutes. Each check reads the database and raises its alert once:
the mark it gives to `raise_alert` names the outage, the day or the channel (ADR 0041).
"""

from __future__ import annotations

import datetime as dt
import logging
from collections import Counter
from collections.abc import Callable

from django.conf import settings
from django.db.migrations.recorder import MigrationRecorder
from django.db.models import Min, QuerySet, Sum
from django.utils import timezone

from common.logging import log_event
from tenderscout.audit import Action
from tenderscout.board.days_off import is_working_day
from tenderscout.board.ready import midnight
from tenderscout.db.models import AuditLog, CrawlRun, Notification
from tenderscout.documents.handover import SENT as HANDED_OVER
from tenderscout.facts.display import board_text
from tenderscout.llm import alerts as llm_alerts
from tenderscout.llm.limits import budget_stop
from tenderscout.monitoring.alerts import (
    LLM_PAUSED,
    NO_NEW_TENDERS,
    RUN_MISSED,
    SENDING_FAILED,
    UNREADABLE,
    raise_alert,
)
from tenderscout.notify.delivery import CHANNEL, FAILED, PENDING, SENDING, TELEGRAM
from tenderscout.scheduling.portals import PORTAL_NAMES, enabled_portals
from tenderscout.scheduling.runs import RunMode, RunStatus

# The night's reading and its documents are done by then, and people start to work.
DAY_ENDS = dt.time(7)
DAY = dt.timedelta(days=1)
READINGS_THAT_WORKED = ("READ", "PACK_READ")
FAILED_TRIES = 2  # "fails twice"
CHANNELS = {CHANNEL: "E-mail", TELEGRAM: "Telegram"}

logger = logging.getLogger("tenderscout.monitoring")


def run_checks() -> None:
    """One that breaks does not stop the others."""
    now = timezone.now()
    for check in CHECKS:
        try:
            check(now)
        except Exception as error:
            log_event(
                logger,
                "monitoring.check_failed",
                level=logging.ERROR,
                exc=error,
                task=getattr(check, "__name__", ""),
            )


def installed_at() -> dt.datetime:
    """When the first migration ran: a new bot gets its first day before a run is missed."""
    first = MigrationRecorder.Migration.objects.aggregate(first=Min("applied"))["first"]
    return first or timezone.now()


def _whole_runs(portal: str) -> QuerySet[CrawlRun]:
    return CrawlRun.objects.filter(
        portal=portal, mode__in=[RunMode.MAIN, RunMode.CATCH_UP]
    )


def run_missed(now: dt.datetime) -> None:
    """No successful run of a portal in 26 hours. Told once per outage."""
    hours = settings.TENDERSCOUT_CONFIG.settings.monitoring.run_missed_hours
    for portal in enabled_portals():
        succeeded = _whole_runs(portal).filter(status=RunStatus.SUCCEEDED)
        last = succeeded.order_by("-finished_at").first()
        since = last.finished_at if last and last.finished_at else installed_at()
        if now - since <= dt.timedelta(hours=hours):
            continue
        name = PORTAL_NAMES[portal]
        what = (
            f"⚠ {name} was not read for more than {hours} hours. The last successful run ended"
            f" {board_text(since)}."
            if last
            else f"⚠ {name} was never read successfully."
        )
        command = f"/rerun {portal.lower()}"
        raise_alert(
            RUN_MISSED,
            {"text": f"{what} /status shows the last run, {command} reads it now."},
            once=f"{portal} after run {last.pk if last else 0}",
        )


def _last_day(now: dt.datetime) -> tuple[dt.datetime, dt.datetime] | None:
    """The 24 hours that ended today at 07:00, or None while they go on."""
    local = timezone.localtime(now)
    end = dt.datetime.combine(local.date(), DAY_ENDS, local.tzinfo)
    return (end - DAY, end) if local >= end else None


def no_new_tenders(now: dt.datetime) -> None:
    """A portal was read and gave nothing new since the start of yesterday, a working day."""
    day = _last_day(now)
    if day is None or not is_working_day(timezone.localdate(day[0])):
        return
    start = midnight(timezone.localdate(day[0]))
    for portal in enabled_portals():
        runs = _whole_runs(portal).filter(started_at__gte=start, started_at__lt=day[1])
        was_read = runs.filter(status=RunStatus.SUCCEEDED).exists()
        if not was_read or runs.aggregate(new=Sum("tenders_new"))["new"]:
            continue
        text = (
            f"⚠ {PORTAL_NAMES[portal]} gave no new tender since {board_text(start)}, and that"
            " was a working day. The bot may be missing them: compare with the portal"
            " yourself."
        )
        raise_alert(
            NO_NEW_TENDERS, {"text": text}, once=f"{portal} {timezone.localdate(start)}"
        )


def unreadable_documents(now: dt.datetime) -> None:
    """More than 10% of a day's documents. A document counts once, by its last reading."""
    day = _last_day(now)
    if day is None:
        return
    start, end = day
    readings = (
        AuditLog.objects.filter(
            action=Action.EXTRACTION, entity="document", at__gte=start, at__lt=end
        )
        .exclude(details__outcome=HANDED_OVER)
        .order_by("id")
        .values_list("entity_id", "details__outcome")
    )
    last = dict(readings)
    kinds = Counter(
        str(outcome) for outcome in last.values() if outcome not in READINGS_THAT_WORKED
    )
    failed, limit = kinds.total(), _extraction_limit()
    if not failed or failed * 100 <= limit * len(last):
        return
    reasons = ", ".join(f"{count} {kind}" for kind, count in kinds.most_common())
    text = (
        f"⚠ {failed} of {len(last)} documents ({failed * 100 / len(last):.0f}%) could not be"
        f" read between {board_text(start)} and {board_text(end)}: {reasons}."
    )
    raise_alert(UNREADABLE, {"text": text}, once=f"{timezone.localdate(end)}")


def _extraction_limit() -> int:
    monitoring = settings.TENDERSCOUT_CONFIG.settings.monitoring
    return int(monitoring.extraction_failure_pct)


def failed_messages(now: dt.datetime) -> None:
    """Messages that failed twice. A broken server fails all of them, so a channel is told once a
    day, and each message once."""
    for channel, name in CHANNELS.items():
        ours = Notification.objects.filter(
            template=SENDING_FAILED, payload__channel=channel
        )
        told = {
            pk for rows in ours.values_list("payload__rows", flat=True) for pk in rows
        }
        failing = (
            Notification.objects.filter(
                channel=channel,
                status__in=[PENDING, SENDING, FAILED],
                payload__attempts__gte=FAILED_TRIES,
            )
            .exclude(template=SENDING_FAILED)
            .exclude(pk__in=told)
            .order_by("id")
        )
        errors = dict(failing.values_list("id", "error"))
        if not errors:
            continue
        kinds = ", ".join(
            sorted({error or "unknown error" for error in errors.values()})
        )
        messages = "1 message" if len(errors) == 1 else f"{len(errors)} messages"
        text = (
            f"⚠ {name}: {messages} could not be sent, after {FAILED_TRIES} or more tries"
            f" ({kinds})."
        )
        raise_alert(
            SENDING_FAILED,
            {"text": text, "channel": channel, "rows": list(errors)},
            once=f"{channel} {timezone.localdate(now)}",
        )


def budget_reached(now: dt.datetime) -> None:
    """The Claude queue tells it when a task has to wait. This tells it also when none is there."""
    if settings.TENDERSCOUT_ENV.llm.production_mode == "off":
        return
    stop = budget_stop(now)
    if stop is None:
        return
    told = Notification.objects.filter(
        template=LLM_PAUSED,
        payload__reason=stop.reason.value,
        payload__resume_at=stop.until.isoformat(),
    )
    if not told.exists():
        llm_alerts.paused(stop)


CHECKS: tuple[Callable[[dt.datetime], None], ...] = (
    run_missed,
    no_new_tenders,
    unreadable_documents,
    failed_messages,
    budget_reached,
)
