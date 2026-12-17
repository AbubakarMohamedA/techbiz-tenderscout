"""`/status`, `/rerun` and `/email`: how the bot itself is doing, and jobs to start (§14.3)."""

from __future__ import annotations

from typing import Any

from celery import current_app
from django.conf import settings
from django.db.models import Count, Sum
from django.utils import timezone
from kombu.exceptions import OperationalError
from redis.exceptions import RedisError

from tenderscout.db.models import CrawlRun, LlmTask, Notification, Tender
from tenderscout.facts.display import board_text
from tenderscout.llm.limits import limited_until
from tenderscout.notify.receivers import is_on
from tenderscout.notify.subject import about, one_line
from tenderscout.scheduling.locks import queue_redis
from tenderscout.scheduling.runs import RunStatus
from tenderscout.telegram.messages import Message, say

PORTALS = {"PPIP": "PPIP", "EGP": "e-GP"}
QUEUES = ("crawl", "process", "llm", "celery")
NO_QUEUE = "The job queue does not answer: nothing was started."
RERUN = "/rerun ppip or /rerun egp: read that portal now."


def status(_: str) -> list[Message]:
    lines = ["Last runs", *(_run(portal) for portal in PORTALS), "", _queues()]
    return say("\n".join([*lines, "", *_claude(), "", _messages()]))


def rerun(arguments: str) -> list[Message]:
    """The portal's main run, which reads a tender once (§8.4). Its lock refuses a second one."""
    portal = arguments.upper().replace("-", "")
    if portal not in PORTALS:
        return say(RERUN)
    name = PORTALS[portal]
    if portal == "EGP" and not settings.TENDERSCOUT_ENV.crawl.egp_enabled:
        return say("e-GP is switched off. Give its files by hand: /intake")
    if CrawlRun.objects.filter(portal=portal, status=RunStatus.RUNNING).exists():
        return say(f"{name} is already being read. /status shows how far.")
    if not _start("crawl.main_run", portal):
        return say(NO_QUEUE)
    return say(f"{name} is read as soon as the crawl worker is free. /status shows it.")


def email(one: Tender, _: str) -> list[Message]:
    """The task sends nobody the same version twice (ADR 0038)."""
    if not is_on():
        return say("E-mail is switched off (NOTIFY_CHANNELS).")
    if not _start("notify.tender_email", one.pk):
        return say(NO_QUEUE)
    return say(
        f"{about(one)}\nIts e-mail is sent now. Whoever has this version gets nothing new."
    )


def _start(task: str, argument: object) -> bool:
    try:
        current_app.send_task(task, args=[argument])
    except OperationalError:
        return False
    return True


def _run(portal: str) -> str:
    name = PORTALS[portal]
    off = portal == "EGP" and not settings.TENDERSCOUT_ENV.crawl.egp_enabled
    runs = CrawlRun.objects.filter(portal=portal)
    last = runs.order_by("-id").first()
    if off or last is None:
        return f"{name}: {'switched off' if off else 'no run yet'}"
    started = board_text(last.started_at) if last.started_at else "at an unknown time"
    counts = (
        f"{last.tenders_seen or 0} seen, {last.tenders_new or 0} new,"
        f" {last.docs_downloaded or 0} files, {last.errors or 0} errors"
    )
    note = f"\n   {one_line(last.notes)}" if last.notes else ""
    return f"{name}: {last.status}, started {started}: {counts}{note}"


def _queues() -> str:
    client: Any = queue_redis()
    try:
        sizes = [f"{name} {client.llen(name)}" for name in QUEUES]
    except RedisError:
        return "Jobs waiting: the job queue does not answer"
    return f"Jobs waiting: {', '.join(sizes)}"


def _claude() -> list[str]:
    """Mode, tasks by status, and what was used today."""
    config = settings.TENDERSCOUT_ENV.llm
    now = timezone.now()
    lines = [f"Claude: {config.production_mode} mode ({config.auth_mode})"]
    if until := limited_until(now):
        lines.append(f"Paused until about {board_text(until)}")
    counted = LlmTask.objects.exclude(status="DONE").values_list("status")
    tasks = [
        f"{count} {str(name).lower().replace('_', ' ')}"
        for name, count in counted.annotate(Count("id")).order_by("status")
    ]
    lines.append(f"Tasks: {', '.join(tasks) or 'none waiting'}")
    midnight = timezone.localtime(now).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    used = LlmTask.objects.filter(finished_at__gte=midnight).aggregate(
        tasks=Count("id"),
        tokens_in=Sum("tokens_in"),
        tokens_out=Sum("tokens_out"),
        usd=Sum("cost_usd"),
    )
    tokens = (used["tokens_in"] or 0) + (used["tokens_out"] or 0)
    cost = f", USD {used['usd']:.2f}" if used["usd"] else ""
    lines.append(f"Today: {used['tasks']} tasks, {tokens:,} tokens{cost}")
    return lines


def _messages() -> str:
    rows = Notification.objects.filter(channel__in=["email", "telegram"])
    counts = {
        status: rows.filter(status=status).count()
        for status in ("PENDING", "FAILED", "UNKNOWN")
    }
    return (
        f"Messages: {counts['PENDING']} waiting, {counts['FAILED']} failed,"
        f" {counts['UNKNOWN']} interrupted"
    )
