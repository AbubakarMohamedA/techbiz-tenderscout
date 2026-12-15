"""The run locks are tested on a real Redis (tools/dev-redis.sh, started by `make check`), in its
own database number. Like the database tests they are never skipped."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from django.conf import settings
from redis import Redis
from redis.exceptions import ConnectionError as RedisConnectionError

START_COMMAND = "tools/dev-redis.sh start"


@pytest.fixture
def redis_client() -> Iterator[Redis]:
    client = Redis.from_url(settings.QUEUE_REDIS_URL)
    try:
        client.flushdb()
    except RedisConnectionError:
        pytest.fail(f"Redis does not answer. Start it with: {START_COMMAND}")
    yield client
    client.flushdb()
    client.close()
