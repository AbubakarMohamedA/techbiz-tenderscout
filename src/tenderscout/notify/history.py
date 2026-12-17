"""What a person was already told about a tender, and what has changed since (§14.5)."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from tenderscout.db.models import Notification
from tenderscout.eligibility import notice_for
from tenderscout.facts.deadlines import DATE_MISSING
from tenderscout.facts.display import board_text
from tenderscout.notify.delivery import SENT, TENDER
from tenderscout.packs.register import Entry, Register
from tenderscout.portals.ledger import UPDATED_MESSAGE


@dataclass(frozen=True)
class History:
    """The same for everybody who had the same e-mails, so they get the same one now."""

    version: int | None = None  # the last one that arrived; None: no e-mail yet
    files: frozenset[str] = frozenset()  # SHA-256 of the documents they have
    verdict: str | None = None
    score: str | None = None


def histories(
    tender_id: int, addresses: Iterable[str], template: str = TENDER
) -> dict[History, list[str]]:
    """Who had what. Each channel has templates of its own."""
    rows = Notification.objects.filter(
        tender_id=tender_id, template=template, status=SENT
    )
    sent: dict[str, list[dict[str, Any]]] = {}
    for recipient, payload in rows.order_by("id").values_list("recipient", "payload"):
        sent.setdefault(str(recipient).casefold(), []).append(payload)
    groups: dict[History, list[str]] = {}
    for address in addresses:
        history = _of(sent.get(address.casefold(), []))
        groups.setdefault(history, []).append(address)
    return groups


def told(tender_id: int, template: str = TENDER) -> set[str]:
    """Who had a message about this tender."""
    rows = Notification.objects.filter(
        tender_id=tender_id, template=template, status=SENT
    )
    return {str(a).casefold() for a in rows.values_list("recipient", flat=True)}


def new_files(register: Register, history: History) -> list[Entry]:
    return [entry for entry in register.files if entry.sha256 not in history.files]


def what_changed(
    tender_id: int, history: History, register: Register, verdict: str, score: str
) -> list[str]:
    """Everything since their last e-mail, also from versions whose e-mail never arrived."""
    queued = Notification.objects.filter(
        tender_id=tender_id,
        template=UPDATED_MESSAGE,
        payload__pack_version__gt=history.version,
    )
    lines: list[str] = []
    for payload in queued.order_by("id").values_list("payload", flat=True):
        for change in payload["changes"]:
            lines += _line(change)
    lines += [f"New document: {entry.name}" for entry in new_files(register, history)]
    if history.verdict and history.verdict != verdict:
        before, now = (notice_for(v).label for v in (history.verdict, verdict))
        lines.append(f"Verdict: {before} → {now}")
    if history.score and history.score != score:
        lines.append(f"Estimated score: {history.score} → {score}")
    return list(dict.fromkeys(lines)) or ["The tender was evaluated again."]


def _of(payloads: list[dict[str, Any]]) -> History:
    if not payloads:
        return History()
    last = payloads[-1]
    files = frozenset(sha for payload in payloads for sha in payload.get("files", ()))
    return History(last["pack_version"], files, last.get("verdict"), last.get("score"))


def _line(change: dict[str, Any]) -> Iterator[str]:
    """The ledger names files by the portal's ids; new ones are listed by name instead."""
    what = change["what"]
    if what == "closing_at":
        yield f"Closing date: {_day(change['before'])} → {_day(change['after'])}"
    elif what == "status":
        yield f"Status: {change['before']} → {change['after']}"
    elif what == "listing":
        yield "The notice on the portal was edited"
    elif removed := len(change.get("removed", ())):
        kind = "addendum" if what == "addenda" else "file"
        plural = {"addendum": "addenda", "file": "files"}[kind]
        yield (
            f"1 {kind} is no longer on the portal"
            if removed == 1
            else f"{removed} {plural} are no longer on the portal"
        )


def _day(moment: str | None) -> str:
    return board_text(datetime.fromisoformat(moment)) if moment else DATE_MISSING
