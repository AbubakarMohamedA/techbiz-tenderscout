"""The classifier inside a portal's run (§8.1, ADR 0037). Claude answers through the queue, in another
worker, while the list is read. After the list the run waits for the rest of the answers, but not
for ever: a tender without one is taken up by the next run."""

from __future__ import annotations

import asyncio

from asgiref.sync import sync_to_async
from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from tenderscout.classify.decisions import (
    OPEN,
    Step,
    apply_answers,
    ask,
    unsettled,
)
from tenderscout.db.models import ProcessingLedger, Tender, TenderSource
from tenderscout.llm import limits
from tenderscout.portals.base import Sleep
from tenderscout.portals.gate import ReadNotice
from tenderscout.portals.types import TenderStub
from tenderscout.portals.wanted import Record
from tenderscout.scheduling.runs import PortalRun

POLL_S = 15


class Classifier:
    """Chooses the tenders of one run; see `portals.wanted.Chooser`."""

    def __init__(self, sleep: Sleep = asyncio.sleep) -> None:
        self._sleep = sleep
        self._asked: dict[int, TenderStub] = {}

    def follow(self, portal: str) -> frozenset[str]:
        """Open tenders that are not decided yet, or wanted but never fetched: Claude answered
        after the run, or the owner promoted them."""
        undecided = Q(tender__is_software=None, tender__software_confidence=None)
        evaluated = ProcessingLedger.objects.values("tender_id")
        not_fetched = Q(tender__is_software=True) & ~Q(tender_id__in=evaluated)
        return frozenset(
            TenderSource.objects.filter(
                undecided | not_fetched,
                portal=portal,
                tender__status=OPEN,
                tender__closing_at__gt=timezone.now(),
            ).values_list("portal_key", flat=True)
        )

    async def choose(
        self, stub: TenderStub, record: Record, read_notice: ReadNotice | None = None
    ) -> bool:
        if await sync_to_async(_is_wanted)(stub):
            return True  # recorded again when it is fetched
        tender_id, _ = await record(stub)
        step = await sync_to_async(ask)(tender_id)
        if step is Step.NEEDS_NOTICE and read_notice is not None:
            stub = await read_notice(stub)
            await record(stub)
            step = await sync_to_async(ask)(tender_id, notice_failed=True)
        if step is Step.WAITING:
            self._asked[tender_id] = stub
        return step is Step.WANTED

    async def late(self, run: PortalRun) -> list[TenderStub]:
        minutes = settings.TENDERSCOUT_CONFIG.settings.classifier.wait_minutes
        for _ in range(minutes * 60 // POLL_S):
            if not await sync_to_async(_worth_waiting)(list(self._asked)):
                break
            await self._sleep(POLL_S)
            await sync_to_async(run.progress)()  # keeps the portal's lock
        await sync_to_async(apply_answers)()
        wanted = await sync_to_async(_software)(list(self._asked))
        return [stub for tender_id, stub in self._asked.items() if tender_id in wanted]


def _is_wanted(stub: TenderStub) -> bool:
    return TenderSource.objects.filter(
        portal=stub.portal, portal_key=stub.portal_key, tender__is_software=True
    ).exists()


def _worth_waiting(tender_ids: list[int]) -> bool:
    """Not while Claude is off or paused: that can take hours (§5.4.1)."""
    now = timezone.now()
    paused = (
        settings.TENDERSCOUT_ENV.llm.production_mode == "off"
        or limits.limited_until(now) is not None
        or limits.budget_stop(now) is not None
    )
    return not paused and bool(unsettled(tender_ids))


def _software(tender_ids: list[int]) -> set[int]:
    found = Tender.objects.filter(pk__in=tender_ids, is_software=True)
    return set(found.values_list("pk", flat=True))
