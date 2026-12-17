"""The metrics of §17.1. They are counted in the database whenever Prometheus asks, not in the
workers: every page, call and message has a row already, so the numbers survive a restart and
no worker needs a port of its own (ADR 0041).
"""

from __future__ import annotations

from collections.abc import Iterator
from threading import Thread
from typing import TYPE_CHECKING

from django.db import connection
from django.db.models import Count, F, IntegerField, QuerySet, Sum
from django.db.models.fields.json import KT
from django.db.models.functions import Cast
from prometheus_client import CollectorRegistry, start_http_server
from prometheus_client.core import (
    CounterMetricFamily,
    GaugeMetricFamily,
    Metric,
    SummaryMetricFamily,
)
from prometheus_client.registry import Collector
from redis.exceptions import RedisError

from tenderscout.audit import Action
from tenderscout.db.models import AuditLog, CrawlRun, LlmTask, Notification, Tender
from tenderscout.documents.handover import SENT as HANDED_OVER
from tenderscout.monitoring.checks import READINGS_THAT_WORKED
from tenderscout.notify.delivery import FAILED, SENT, UNKNOWN
from tenderscout.scheduling.queues import queue_sizes
from tenderscout.scheduling.runs import RunStatus

if TYPE_CHECKING:
    from wsgiref.simple_server import WSGIServer

ADDRESS, PORT = "127.0.0.1", 9464
BROKEN_RUNS = {RunStatus.FAILED: "run_failed", RunStatus.HALTED: "run_halted"}


def registry() -> CollectorRegistry:
    """Ours only: nothing about this process or its Python."""
    made = CollectorRegistry()
    made.register(BotMetrics())
    return made


def serve(port: int = PORT) -> tuple[WSGIServer, Thread]:
    """Answer Prometheus on this machine, in a thread of its own. Raises OSError when the port is
    taken."""
    return start_http_server(port, addr=ADDRESS, registry=registry())


class BotMetrics(Collector):
    def describe(self) -> list[Metric]:
        """Registering must not read the database."""
        return []

    def collect(self) -> Iterator[Metric]:
        try:
            yield from _crawls()
            yield from _tenders_and_documents()
            yield from _claude()
            yield _notifications()
            yield _queues()
        finally:
            # Each scrape has a thread of its own, and so a connection of its own.
            if not connection.in_atomic_block:
                connection.close()


def _crawls() -> Iterator[Metric]:
    pages = CounterMetricFamily("crawl_pages", "Portal pages read.", labels=["portal"])
    new = CounterMetricFamily("tenders_new", "New tenders.", labels=["portal"])
    errors = CounterMetricFamily(
        "crawl_errors",
        "Pages that could not be read, and runs that failed or were halted.",
        labels=["portal", "type"],
    )
    duration = SummaryMetricFamily(
        "crawl_run_duration_seconds", "How long runs took.", labels=["portal"]
    )
    documents = 0
    runs = CrawlRun.objects.exclude(portal=None).order_by("portal")
    for row in runs.values("portal").annotate(
        pages=Sum("pages_visited"),
        new=Sum("tenders_new"),
        errors=Sum("errors"),
        documents=Sum("docs_downloaded"),
    ):
        pages.add_metric([row["portal"]], row["pages"] or 0)
        new.add_metric([row["portal"]], row["new"] or 0)
        errors.add_metric([row["portal"], "page"], row["errors"] or 0)
        documents += row["documents"] or 0
    broken = runs.filter(status__in=list(BROKEN_RUNS)).values("portal", "status")
    for one in broken.annotate(count=Count("id")).order_by("portal", "status"):
        kind = BROKEN_RUNS[RunStatus(one["status"])]
        errors.add_metric([one["portal"], kind], one["count"])
    ended = runs.exclude(status=RunStatus.SKIPPED).filter(finished_at__isnull=False)
    for took in ended.values("portal").annotate(
        count=Count("id"), took=Sum(F("finished_at") - F("started_at"))
    ):
        seconds = took["took"].total_seconds() if took["took"] else 0
        duration.add_metric([took["portal"]], took["count"], seconds)
    yield from (pages, new, errors, duration)
    yield _counter("docs_downloaded", "Files downloaded from the portals.", documents)


def _tenders_and_documents() -> Iterator[Metric]:
    software = Tender.objects.filter(is_software=True).count()
    yield _counter("software_tenders_new", "Software tenders found.", software)
    readings: QuerySet[AuditLog] = AuditLog.objects.filter(
        action=Action.EXTRACTION, entity="document"
    )
    ocr = readings.filter(details__has_key="ocr_pages").aggregate(
        pages=Sum(Cast(KT("details__ocr_pages"), IntegerField()))
    )
    yield _counter("ocr_pages", "Pages read by OCR.", ocr["pages"] or 0)
    failed = readings.exclude(
        details__outcome__in=[*READINGS_THAT_WORKED, HANDED_OVER]
    ).count()
    yield _counter("extraction_failures", "Documents that could not be read.", failed)


def _claude() -> Iterator[Metric]:
    tokens = CounterMetricFamily(
        "llm_tokens", "Claude tokens, in and out, by kind of task.", labels=["stage"]
    )
    cost = 0.0
    for row in (
        LlmTask.objects.values("kind")
        .annotate(into=Sum("tokens_in"), out=Sum("tokens_out"), cost=Sum("cost_usd"))
        .order_by("kind")
    ):
        used = (row["into"] or 0) + (row["out"] or 0)
        if used:
            tokens.add_metric([row["kind"] or "unknown"], used)
        cost += float(row["cost"] or 0)
    yield tokens
    yield _counter("llm_cost_usd", "What Claude cost, in USD.", cost)


def _notifications() -> Metric:
    metric = CounterMetricFamily(
        "notifications_sent",
        "Messages that arrived, failed for good or were interrupted.",
        labels=["channel", "status"],
    )
    ended = Notification.objects.filter(
        channel__isnull=False, status__in=[SENT, FAILED, UNKNOWN]
    )
    for row in (
        ended.values("channel", "status")
        .annotate(count=Count("id"))
        .order_by("channel", "status")
    ):
        metric.add_metric([row["channel"], row["status"]], row["count"])
    return metric


def _queues() -> Metric:
    """Without samples while the job queue does not answer: the other metrics still come."""
    metric = GaugeMetricFamily(
        "queue_depth", "Jobs waiting for a worker.", labels=["queue"]
    )
    try:
        for name, size in queue_sizes().items():
            metric.add_metric([name], size)
    except RedisError:
        pass
    return metric


def _counter(name: str, about: str, value: float) -> Metric:
    return CounterMetricFamily(name, about, value=value)
