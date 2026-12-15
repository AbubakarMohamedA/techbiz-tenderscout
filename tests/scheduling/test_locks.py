"""One run per portal at a time (§6.1): the lock in Redis, on a real server."""

from __future__ import annotations

import time

import pytest
from redis import Redis

from tenderscout.scheduling.locks import LOCK_TTL_S, LockLost, PortalBusy, PortalLock

pytestmark = [pytest.mark.fr("FR-007"), pytest.mark.usefixtures("redis_client")]

SHORT_S = 0.2


def test_a_second_lock_for_the_same_portal_is_refused() -> None:
    PortalLock("PPIP").acquire()
    with pytest.raises(PortalBusy, match="PPIP"):
        PortalLock("PPIP").acquire()


def test_the_portals_do_not_block_each_other() -> None:
    PortalLock("PPIP").acquire()
    PortalLock("EGP").acquire()


def test_a_released_lock_can_be_taken_again() -> None:
    first = PortalLock("PPIP")
    first.acquire()
    first.release()
    PortalLock("PPIP").acquire()


def test_the_lock_expires_after_its_ttl() -> None:
    PortalLock("PPIP", ttl_s=SHORT_S).acquire()
    with pytest.raises(PortalBusy):
        PortalLock("PPIP").acquire()
    time.sleep(SHORT_S * 2)
    PortalLock("PPIP").acquire()


def test_the_default_ttl_is_set_in_redis(redis_client: Redis) -> None:
    PortalLock("PPIP").acquire()
    (key,) = redis_client.keys("*")
    assert LOCK_TTL_S * 1000 - 5000 < redis_client.pttl(key) <= LOCK_TTL_S * 1000


def test_renewing_keeps_the_lock_for_a_whole_ttl_more(redis_client: Redis) -> None:
    lock = PortalLock("PPIP", ttl_s=60)
    lock.acquire()
    (key,) = redis_client.keys("*")
    redis_client.pexpire(key, 5000)
    lock.renew()
    assert 55_000 < redis_client.pttl(key) <= 60_000


def test_an_expired_lock_cannot_be_renewed_and_leaves_the_new_holder_alone() -> None:
    old = PortalLock("PPIP", ttl_s=SHORT_S)
    old.acquire()
    time.sleep(SHORT_S * 2)
    new = PortalLock("PPIP")
    new.acquire()
    with pytest.raises(LockLost):
        old.renew()
    old.release()  # must not free the new holder's lock
    new.renew()


def test_an_unknown_portal_is_refused() -> None:
    with pytest.raises(ValueError, match="ppip"):
        PortalLock("ppip")
