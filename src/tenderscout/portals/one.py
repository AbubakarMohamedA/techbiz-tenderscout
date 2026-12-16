"""One tender, fetched now rather than at night: what /promote asks for (§9.1, ADR 0037). Each
adapter's `read_one` finds it in the active list with `find`, then fetches it as a night would."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import aclosing

from asgiref.sync import sync_to_async

from tenderscout.portals.types import TenderStub
from tenderscout.scheduling.runs import PortalRun, RunStatus

NOT_LISTED = "The tender is no longer in the active list"


async def find(
    listed: AsyncGenerator[TenderStub], key: str, run: PortalRun
) -> TenderStub | None:
    """The tender with this portal key. If the list does not have it, the run ends here."""
    async with aclosing(listed) as stubs:
        async for stub in stubs:
            if stub.portal_key == key:
                return stub
    await sync_to_async(run.finish)(RunStatus.SUCCEEDED, NOT_LISTED)
    return None
