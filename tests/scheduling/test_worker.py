"""The real processes. The whole path once, with nothing faked: Beat's scheduler sends the main run to Redis, a real
worker process takes it from the crawl queue and records the runs in PostgreSQL."""

from __future__ import annotations

import json
import os
import shelve
import subprocess
import sys
import time
from pathlib import Path

import pytest
from celery.beat import Scheduler
from django.db import connection
from redis import Redis

from config.celery import app
from tenderscout.db.models import CrawlRun

pytestmark = pytest.mark.fr("FR-007")

SRC = Path(__file__).resolve().parents[2] / "src"
CELERY = (sys.executable, "-m", "celery", "--workdir", str(SRC), "-A", "config")


def _database_url() -> str:
    db = connection.settings_dict
    login = f"{db['USER']}:{db['PASSWORD']}" if db["PASSWORD"] else db["USER"]
    return f"postgresql://{login}@{db['HOST']}:{db['PORT']}/{db['NAME']}"


def _wait_for_finished_runs(count: int, worker: subprocess.Popen[str]) -> None:
    deadline = time.monotonic() + 40
    while CrawlRun.objects.filter(finished_at__isnull=False).count() < count:
        if worker.poll() is not None or time.monotonic() > deadline:
            return  # the assertions of the test say what is missing
        time.sleep(0.2)


@pytest.mark.django_db(transaction=True)
def test_beat_sends_the_main_run_and_a_worker_records_it(redis_client: Redis) -> None:
    scheduler = Scheduler(app)
    scheduler.apply_async(scheduler.schedule["main-run"])
    assert redis_client.llen("crawl") == 1

    env = os.environ | {
        "DJANGO_SETTINGS_MODULE": "config.settings.test",
        "DATABASE_URL": _database_url(),  # the test database, not the dev one
    }
    worker = subprocess.Popen(  # noqa: S603 - fixed interpreter and arguments
        [*CELERY, "worker", "-Q", "crawl", "-c", "1"],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        _wait_for_finished_runs(2, worker)
    finally:
        worker.terminate()
        output, _ = worker.communicate(timeout=30)

    runs = CrawlRun.objects.order_by("id").values_list("portal", "mode", "status")
    # Both main runs start their crawlers (FR-009, FR-011), which the test settings keep off
    # the real portals (ADR 0031), so the runs are recorded as FAILED.
    assert list(runs) == [
        ("PPIP", "MAIN", "FAILED"),
        ("EGP", "MAIN", "FAILED"),
    ], output
    assert output.count("run.failed") == 2, output
    assert "BrowserRefused" in output
    assert worker.returncode == 0, output
    # The worker's log lines are our JSON lines.
    events = [json.loads(x)["event"] for x in output.splitlines() if x.startswith("{")]
    assert any("succeeded" in event for event in events), output


@pytest.mark.usefixtures("redis_client")
def test_the_beat_process_starts_with_our_schedule(tmp_path: Path) -> None:
    stored = tmp_path / "celerybeat-schedule"
    beat = subprocess.Popen(  # noqa: S603 - fixed interpreter and arguments
        [*CELERY, "beat", "-s", str(stored)],
        env=os.environ | {"DJANGO_SETTINGS_MODULE": "config.settings.test"},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline and beat.poll() is None:
        if list(tmp_path.iterdir()):  # the schedule was read and stored
            break
        time.sleep(0.2)
    time.sleep(1)
    running = beat.poll() is None
    beat.terminate()
    output, _ = beat.communicate(timeout=30)
    assert running, output
    assert "Traceback" not in output
    # Celery beat writes this file with shelve; the test made it, so reading it is safe.
    # nosemgrep: python.lang.security.deserialization.pickle.avoid-shelve
    with shelve.open(str(stored), flag="r") as saved:  # noqa: S301 - our own file
        assert set(saved["entries"]) == set(app.conf.beat_schedule)
