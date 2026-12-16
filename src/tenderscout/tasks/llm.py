"""The Claude queue as a Celery job (§5.4.1), on the `llm` queue with a worker of its own (§18.1)."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from celery import shared_task
from celery.signals import worker_ready

from tenderscout import classify

# Registers the EXTRACT and MISSED_ITEMS kinds.
from tenderscout.extract import prompts as prompts
from tenderscout.llm import queue, runner

QUEUE = "llm"


@shared_task(name="llm.run_queue")
def run_queue() -> None:
    """Beat sends this every minute, so nothing has to be started by hand after a limit."""
    runner.drain()
    classify.apply_answers()


@worker_ready.connect
def _worker_ready(sender: Any = None, **_: object) -> None:
    release_on_start(sender.app.amqp.queues.consume_from)


def release_on_start(queues: Iterable[str]) -> None:
    """The one LLM worker service starts: take over what the last one left RUNNING."""
    if QUEUE in queues:
        queue.release_interrupted()
