"""How many jobs wait in each queue of CELERY_TASK_ROUTES; `celery` is the default one."""

from __future__ import annotations

from typing import Any

from tenderscout.scheduling.locks import queue_redis

QUEUES = ("crawl", "process", "llm", "celery")


def queue_sizes() -> dict[str, int]:
    """Raises RedisError when the job queue does not answer."""
    client: Any = queue_redis()
    return {name: int(client.llen(name)) for name in QUEUES}
