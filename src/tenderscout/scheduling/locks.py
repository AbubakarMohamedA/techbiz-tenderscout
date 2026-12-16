"""One run per portal at a time: a lock in Redis that expires by itself (§6.1).

The holder renews the lock while it works, so the TTL only has to outlast the longest wait
between two pages (§3.1 R7: back-off of about 13 minutes). After a crash the portal is free again
within the TTL, before the next catch-up run (§8.1). Without Redis no run starts.
"""

from __future__ import annotations

import logging
from functools import cache

from django.conf import settings
from redis import Redis
from redis.exceptions import LockNotOwnedError, RedisError

from common.logging import log_event
from tenderscout.db.choices import PORTALS

LOCK_TTL_S = 30 * 60

logger = logging.getLogger("tenderscout.scheduling")


class PortalBusy(Exception):
    """Another run holds this portal's lock."""


class LockLost(Exception):
    """This run's lock expired, so another run may have started: stop at once."""


@cache
def _client(url: str) -> Redis:
    return Redis.from_url(url, socket_connect_timeout=5, socket_timeout=5)


def queue_redis() -> Redis:
    """The Redis of the job queue and the locks."""
    return _client(settings.QUEUE_REDIS_URL)


class PortalLock:
    def __init__(self, portal: str, ttl_s: float = LOCK_TTL_S) -> None:
        if portal not in PORTALS:
            raise ValueError(f"unknown portal {portal!r}: use {' or '.join(PORTALS)}")
        self.portal = portal
        self._ttl_s = ttl_s
        self._lock = queue_redis().lock(
            f"tenderscout:run:{portal}",
            timeout=ttl_s,
            blocking=False,
            thread_local=False,
        )

    def acquire(self) -> None:
        if not self._lock.acquire():
            raise PortalBusy(f"a run for {self.portal} is already in progress")

    def renew(self) -> None:
        """Hold the lock for a whole TTL from now."""
        try:
            self._lock.extend(self._ttl_s, replace_ttl=True)
        except LockNotOwnedError as exc:
            raise LockLost(f"the lock for {self.portal} expired") from exc

    def release(self) -> None:
        """Free the portal. Never raises: a lock that cannot be released expires anyway."""
        try:
            self._lock.release()
        except RedisError as exc:  # also when it expired and was taken over
            log_event(
                logger,
                "run.lock_not_released",
                level=logging.WARNING,
                portal=self.portal,
                errorName=type(exc).__name__,
            )
