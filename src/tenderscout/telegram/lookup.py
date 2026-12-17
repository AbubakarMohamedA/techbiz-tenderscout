"""Which tender the owner means: its number, or its reference as the portal writes it (§14.3)."""

from __future__ import annotations

from collections.abc import Callable

from tenderscout.db.models import Tender
from tenderscout.notify.subject import about
from tenderscout.portals.by_hand import normalise_ref
from tenderscout.telegram.messages import Message, say

MAX_ID = 2**63 - 1  # bigint

type Run = Callable[[str], list[Message]]


def find(text: str) -> list[Tender]:
    """The tender with this number, or else every tender with this reference."""
    tenders = Tender.objects.select_related("pe")
    if text.isascii() and text.isdigit() and int(text) <= MAX_ID:
        if by_id := tenders.filter(pk=int(text)).first():
            return [by_id]
    reference = normalise_ref(text)
    if not reference:
        return []
    return list(tenders.filter(tender_ref_normalised=reference).order_by("pk"))


def on_tender(
    run: Callable[[Tender, str], list[Message]], usage: str, *, whole: bool = False
) -> Run:
    """A command about one tender: `run` gets the tender and what follows it. `whole`: everything
    typed is the number or the reference, which may have spaces."""

    def command(arguments: str) -> list[Message]:
        if not arguments:
            return say(usage)
        which, _, rest = (
            (arguments, "", "")
            if whole
            else arguments.replace("\n", " ").partition(" ")
        )
        found = find(which)
        if not found:
            return say(f"There is no tender {which[:100]}. /open lists them.")
        if len(found) > 1:
            lines = [f"/tender {one.pk} · {about(one)}" for one in found]
            return say("\n".join(["Which one? Use its number.", *lines]))
        return run(found[0], rest.strip())

    return command
