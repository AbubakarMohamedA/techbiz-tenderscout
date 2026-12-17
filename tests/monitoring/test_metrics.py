"""The metrics of blueprint §17.1, and the page on 127.0.0.1 that Prometheus reads."""

from __future__ import annotations

from decimal import Decimal
from typing import Any
from urllib.request import urlopen

import pytest
from celery import current_app
from django.core.management import CommandError, call_command
from prometheus_client import generate_latest
from prometheus_client.parser import text_string_to_metric_families
from redis import Redis

from tenderscout.db.models import AuditLog, LlmTask, Notification
from tenderscout.llm.queue import Priority, enqueue
from tenderscout.llm.runner import drain
from tenderscout.monitoring import metrics
from tenderscout.scheduling import queues
from tests.board.nights import at
from tests.db.factories import make_tender
from tests.llm.conftest import Chunks, llm_env, queue
from tests.llm.conftest import clock as clock
from tests.llm.fake_client import FakeClaude
from tests.monitoring.nights import document_read, read

__all__ = ["llm_env", "queue"]

pytestmark = [
    pytest.mark.fr("FR-047"),
    pytest.mark.django_db,
    pytest.mark.usefixtures("redis_client"),
]


def scraped() -> dict[tuple[str, ...], float]:
    """Every sample as Prometheus reads it: (name, label values...) -> value."""
    page = generate_latest(metrics.registry()).decode()
    return {
        (sample.name, *sample.labels.values()): sample.value
        for family in text_string_to_metric_families(page)
        for sample in family.samples
    }


# Test: Metrics `llm_tokens_total` and `llm_cost_usd_total` increase with fake LLM calls
def test_tokens_and_cost_increase_with_every_call(
    queue: Chunks, fake_llm: FakeClaude
) -> None:
    fake_llm.cost = Decimal("0.0250")
    assert ("llm_tokens_total", "EXTRACT") not in scraped()
    assert scraped()["llm_cost_usd_total",] == 0

    enqueue("EXTRACT", priority=Priority.NIGHTLY, params={"n": 1})
    drain()
    first = scraped()
    assert first["llm_tokens_total", "EXTRACT"] == 110  # 100 in and 10 out
    assert first["llm_cost_usd_total",] == pytest.approx(0.025)

    enqueue("EXTRACT", priority=Priority.NIGHTLY, params={"n": 2})
    enqueue("DRAFT", priority=Priority.NIGHTLY, params={"n": 2})
    drain()
    second = scraped()
    assert second["llm_tokens_total", "EXTRACT"] == 220
    assert second["llm_tokens_total", "DRAFT"] == 110
    assert second["llm_cost_usd_total",] == pytest.approx(0.075)


def test_a_call_whose_answer_was_no_good_counts_too(
    queue: Chunks, fake_llm: FakeClaude
) -> None:
    fake_llm.default = "not json"
    enqueue("EXTRACT", priority=Priority.NIGHTLY, params={"n": 1})
    drain()
    assert LlmTask.objects.get().status == "FAILED"
    assert scraped()["llm_tokens_total", "EXTRACT"] == 110 * len(fake_llm.calls)


def test_the_crawl_metrics_per_portal() -> None:
    counted: dict[str, Any] = {"pages_visited": 10, "docs_downloaded": 4, "errors": 2}
    read("PPIP", "2026-12-16 00:00", **counted)
    read("PPIP", "2026-12-17 00:00", **counted)
    read("EGP", "2026-12-17 00:00", status="FAILED", notes="TimeoutError", errors=1)
    read("EGP", "2026-12-17 08:00", status="HALTED", notes="CAPTCHA: on /tender")
    read("EGP", "2026-12-17 12:00", status="RUNNING", finished_at=None)
    read("EGP", "2026-12-17 13:00", status="SKIPPED")
    found = scraped()
    assert found["crawl_pages_total", "PPIP"] == 20
    assert found["docs_downloaded_total",] == 8
    assert found["tenders_new_total", "PPIP"] == 6
    assert found["crawl_errors_total", "PPIP", "page"] == 4
    assert found["crawl_errors_total", "EGP", "page"] == 1
    assert found["crawl_errors_total", "EGP", "run_failed"] == 1
    assert found["crawl_errors_total", "EGP", "run_halted"] == 1
    assert found["crawl_run_duration_seconds_count", "EGP"] == 2
    assert found["crawl_run_duration_seconds_sum", "PPIP"] == 3600


def test_the_tender_and_document_metrics() -> None:
    make_tender(is_software=True)
    make_tender(is_software=False)
    make_tender()
    for number, outcome in enumerate(
        ["SENT", "READ", "PACK_READ", "ConversionFailed", "ArchiveRefused"]
    ):
        document_read(number, outcome)
    for pages in (3, 4):
        AuditLog.objects.create(
            at=at("2026-12-17 01:00"),
            actor="SYSTEM",
            action="EXTRACTION",
            entity="document",
            entity_id="9",
            details={"outcome": "READ", "ocr_pages": pages},
        )
    found = scraped()
    assert found["software_tenders_new_total",] == 1
    assert found["extraction_failures_total",] == 2
    assert found["ocr_pages_total",] == 7


def test_the_notification_metrics() -> None:
    for channel, status in [
        ("email", "SENT"),
        ("email", "SENT"),
        ("telegram", "FAILED"),
        ("email", "PENDING"),  # nothing was sent yet
        (None, "PENDING"),
    ]:
        Notification.objects.create(channel=channel, status=status)
    found = {
        key: value
        for key, value in scraped().items()
        if key[0] == "notifications_sent_total"
    }
    assert found == {
        ("notifications_sent_total", "email", "SENT"): 2,
        ("notifications_sent_total", "telegram", "FAILED"): 1,
    }


def test_the_queue_depth(redis_client: Redis) -> None:
    current_app.send_task("process.document", args=[1], queue="process")
    found = scraped()
    assert found["queue_depth", "process"] == 1
    assert found["queue_depth", "crawl"] == 0


def test_without_redis_the_other_metrics_are_still_there(
    monkeypatch: pytest.MonkeyPatch, settings: Any
) -> None:
    settings.QUEUE_REDIS_URL = "redis://127.0.0.1:1/0"
    found = scraped()
    assert not [key for key in found if key[0] == "queue_depth"]
    assert ("llm_cost_usd_total",) in found


def test_every_metric_of_the_blueprint_is_there() -> None:
    page = generate_latest(metrics.registry()).decode()
    names = {line.split()[2] for line in page.splitlines() if line.startswith("# TYPE")}
    assert names == {
        "crawl_pages_total",
        "crawl_errors_total",
        "crawl_run_duration_seconds",
        "tenders_new_total",
        "software_tenders_new_total",
        "docs_downloaded_total",
        "ocr_pages_total",
        "extraction_failures_total",
        "llm_tokens_total",
        "llm_cost_usd_total",
        "notifications_sent_total",
        "queue_depth",
    }


def test_the_queues_are_those_the_jobs_go_to(settings: Any) -> None:
    routed = {route["queue"] for route in settings.CELERY_TASK_ROUTES.values()}
    assert set(queues.QUEUES) == routed | {"celery"}


# --- the page -----------------------------------------------------------------------------------
@pytest.mark.django_db(transaction=True)
def test_the_page_is_served_on_this_machine_only() -> None:
    make_tender(is_software=True)
    server, thread = metrics.serve(0)
    try:
        host, port = server.server_address[:2]
        assert host == "127.0.0.1"
        with urlopen(f"http://127.0.0.1:{port}/metrics", timeout=10) as answer:
            page = answer.read().decode()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
    assert "software_tenders_new_total 1.0" in page
    assert "python_info" not in page


def test_the_command_says_when_the_port_is_taken() -> None:
    server, thread = metrics.serve(0)
    try:
        with pytest.raises(CommandError, match="port"):
            call_command("metrics", port=server.server_address[1])
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_the_command_serves_until_it_is_stopped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Stopped:
        def join(self) -> None:
            raise KeyboardInterrupt

    class Server:
        server_address = ("127.0.0.1", 9464)
        closed = False

        def shutdown(self) -> None:
            self.closed = True

        def server_close(self) -> None:
            pass

    server = Server()
    asked: list[int] = []

    def serve(port: int) -> tuple[Server, Stopped]:
        asked.append(port)
        return server, Stopped()

    monkeypatch.setattr(metrics, "serve", serve)
    call_command("metrics")
    assert asked == [9464]
    assert server.closed
