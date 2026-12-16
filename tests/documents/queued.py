"""What waits in a Celery queue on the tests' Redis: nothing takes the jobs out."""

from __future__ import annotations

import base64
import json
from typing import Any

from redis import Redis


def queued(client: Redis, queue: str) -> list[tuple[str, list[Any]]]:
    """(task name, arguments) of every job, in the order in which they were sent."""
    found = []
    messages: Any = client.lrange(queue, 0, -1)
    for message in reversed(messages):
        envelope = json.loads(message)
        arguments = json.loads(base64.b64decode(envelope["body"]))[0]
        found.append((envelope["headers"]["task"], arguments))
    return found


def sent_documents(client: Redis) -> list[int]:
    """The ids of the `document` rows that wait for the processor."""
    jobs = queued(client, "process")
    assert {task for task, _ in jobs} <= {"process.document"}
    return [arguments[0] for _, arguments in jobs]
