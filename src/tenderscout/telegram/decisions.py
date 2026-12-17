"""`/pursue`, `/skip` and `/watch`, typed or pressed (§14.3). A person's decision always wins over the
automatic Watch, and is never changed back by the bot (§11.8): the newest row counts."""

from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from tenderscout import audit
from tenderscout.compliance import check_pursued_tenders
from tenderscout.db.models import Tender, TenderDecision
from tenderscout.facts import deadlines
from tenderscout.notify.subject import about
from tenderscout.telegram.messages import Message, say

OWNER = "OWNER"  # a role, never a name


def pursue(one: Tender, note: str) -> list[Message]:
    return _decide(one, "PURSUE", note)


def skip(one: Tender, reason: str) -> list[Message]:
    if not reason:
        return say(f"Add the reason: /skip {one.pk} <reason>")
    return _decide(one, "SKIP", reason)


def watch(one: Tender, note: str) -> list[Message]:
    return _decide(one, "WATCH", note)


def press(one: Tender, decision: str) -> list[Message]:
    """A button gives no reason."""
    return _decide(one, decision, "")


@transaction.atomic
def _decide(one: Tender, decision: str, reason: str) -> list[Message]:
    Tender.objects.select_for_update().get(
        pk=one.pk
    )  # two presses, one after the other
    rows = TenderDecision.objects.filter(tender=one)
    last = rows.order_by("decided_at", "id").last()
    same = last and (last.decision, last.reason or "", last.decided_by)
    [closing] = deadlines([one.pk])
    said = f"{about(one)}\n{decision.capitalize()}. Closes: {closing.text}"
    if same == (decision, reason, OWNER):
        return say(f"{said}\nThat was recorded before.")
    row = TenderDecision.objects.create(
        tender=one,
        decision=decision,
        reason=reason or None,
        decided_by=OWNER,
        decided_at=timezone.now(),
    )
    audit.record(
        audit.Action.DECISION,
        actor=OWNER,
        entity="tender_decision",
        entity_id=row.pk,
        tender_id=one.pk,
        details={"decision": decision},
    )
    if decision == "PURSUE":
        check_pursued_tenders()  # what runs out before it closes is told in a message of its own
    if decision == "SKIP" and not reason:
        said += f"\nTo keep the reason: /skip {one.pk} <reason>"
    return say(said)
