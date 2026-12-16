"""Which recorded tenders get their documents, for both portals, after the category gate
(tenderscout.portals.gate). The nightly runs use the classifier (`classify.night.Classifier`);
a plain function is enough where the answer is known at once."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Protocol

from tenderscout.portals.gate import ReadNotice
from tenderscout.portals.types import TenderStub
from tenderscout.scheduling.runs import PortalRun

Wanted = Callable[[TenderStub], bool]
Record = Callable[[TenderStub], Awaitable[tuple[int, bool]]]  # row id, and whether new


class Chooser(Protocol):
    def follow(self, portal: str) -> frozenset[str]:
        """The portal's keys of tenders to look for, however long ago they were published."""

    async def choose(
        self, stub: TenderStub, record: Record, read_notice: ReadNotice | None = None
    ) -> bool:
        """Whether to fetch its documents now. If not, the tender is recorded here."""

    async def late(self, run: PortalRun) -> list[TenderStub]:
        """After the list: the tenders that turned out to be wanted since."""


class ByFunction:
    """A function decides. The other tenders are recorded if there is a gate to admit them."""

    def __init__(self, wanted: Wanted, *, record_others: bool) -> None:
        self._wanted = wanted
        self._record_others = record_others

    def follow(self, portal: str) -> frozenset[str]:
        return frozenset()

    async def choose(
        self, stub: TenderStub, record: Record, read_notice: ReadNotice | None = None
    ) -> bool:
        if self._wanted(stub):
            return True
        if self._record_others:
            await record(stub)
        return False

    async def late(self, run: PortalRun) -> list[TenderStub]:
        return []


def chooser(wanted: Wanted | Chooser, *, record_others: bool) -> Chooser:
    if callable(wanted):
        return ByFunction(wanted, record_others=record_others)
    return wanted


def nothing_yet(_stub: TenderStub) -> bool:
    """No document is fetched: the run only records what the category gate keeps (ADR 0034)."""
    return False
