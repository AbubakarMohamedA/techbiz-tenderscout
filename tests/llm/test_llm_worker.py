"""The Celery side: Beat looks at the queue every minute, on a queue of its own, and a worker
that starts takes over what was cut off."""

from __future__ import annotations

import pytest
from django.conf import settings

from config.celery import app
from tenderscout.llm.queue import Priority, enqueue
from tenderscout.tasks import llm
from tests.llm.conftest import Chunks, statuses

pytestmark = [pytest.mark.fr("FR-005"), pytest.mark.django_db]


def test_beat_looks_at_the_queue_every_minute() -> None:
    """This is what makes work resume by itself after a limit."""
    entry = app.conf.beat_schedule["llm-queue"]
    assert entry["task"] == "llm.run_queue"
    assert entry["schedule"].minute == set(range(60))
    assert entry["options"]["expires"] <= 60  # looks do not pile up behind a long one


def test_claude_tasks_do_not_wait_behind_crawls_or_downloads() -> None:
    route = app.amqp.router.route({}, "llm.run_queue")
    assert route["queue"].name == "llm"


def test_the_task_works_through_the_queue(queue: Chunks) -> None:
    enqueue("EXTRACT", priority=Priority.NIGHTLY)
    llm.run_queue.apply(throw=True)
    assert statuses() == ["DONE"]


@pytest.mark.parametrize(("queues", "released"), [("llm", True), ("crawl", False)])
def test_a_starting_llm_worker_releases_interrupted_tasks(
    queue: Chunks, queues: str, released: bool
) -> None:
    (task,) = enqueue("EXTRACT", priority=Priority.NIGHTLY)
    type(task).objects.filter(pk=task.pk).update(status="RUNNING")
    llm.release_on_start(queues.split(","))
    llm.run_queue.apply(throw=True)
    assert statuses() == (["DONE"] if released else ["RUNNING"])


def test_claude_is_off_in_tests_unless_a_test_turns_it_on() -> None:
    assert settings.TENDERSCOUT_ENV.llm.production_mode == "off"
    assert not settings.TENDERSCOUT_ENV.llm.oauth_token
    assert not settings.TENDERSCOUT_ENV.llm.api_key
