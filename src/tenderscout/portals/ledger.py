"""Read-once ledger (§8.4, ADR 0036): a tender is read and evaluated once, then again only when it
changed.

Each night, for every tender the classifier wants:

    verdict = check(tender_id, stub)        # before anything is opened or downloaded
    if verdict.needs_documents:             # NEW or CHANGED: soonest closing first
        ...download its files (the ones already had are not asked for again, R8)...
    work = done(verdict)                    # ledger, audit log, UPDATED / CANCELLED messages
    if work is not None:
        pipeline(work)                      # processing → extraction → ... (later FRs)

The fingerprint is the sha256 of what the portal's list shows: the closing date, the portal's ids of
the tender's files and addenda, and the status. e-GP's list shows no files, so its row stands in
for them. The snapshot behind each fingerprint is kept in the audit log, per portal, so a change
can say what changed ("closing date moved from 17 Dec to 23 Dec").
"""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Callable, Iterable, Mapping
from dataclasses import asdict, dataclass, field, replace
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from django.db import transaction
from django.utils import timezone

from common.logging import log_event
from tenderscout import audit
from tenderscout.db.models import AuditLog, Notification, ProcessingLedger, TenderSource
from tenderscout.portals import downloads
from tenderscout.portals.types import TenderStub

ENTITY = "processing_ledger"
OPEN, CANCELLED = "OPEN", "CANCELLED"
UPDATED_MESSAGE, CANCELLED_MESSAGE = "UPDATED", "CANCELLED"
QUEUED = "PENDING"  # as the system alerts: the senders send what is PENDING
LIST_COUNTERS = frozenset({"totalCount"})  # e-GP repeats the tab's total in every row

logger = logging.getLogger("tenderscout.portals")


class Seen(StrEnum):
    NEW = "NEW"  # not in the ledger: the full pipeline
    UNCHANGED = "UNCHANGED"  # skipped completely
    CHANGED = "CHANGED"  # new files only, re-evaluated, pack v(n+1), UPDATED message
    CANCELLED = (
        "CANCELLED"  # one CANCELLED message if it was notified, then not tracked
    )
    JOINED = "JOINED"  # first seen on this portal, already evaluated from the other one


@dataclass(frozen=True)
class Snapshot:
    """What one portal's list shows of a tender. `closing_at` is in UTC, ISO 8601."""

    closing_at: str | None
    status: str
    documents: tuple[str, ...] = ()
    addenda: tuple[str, ...] = ()
    listing: str | None = None  # e-GP: digest of the list row

    @classmethod
    def of(cls, stub: TenderStub) -> Snapshot:
        return cls(
            closing_at=_utc(stub.close_at),
            status=CANCELLED if stub.terminated else OPEN,
            documents=tuple(sorted({d.portal_doc_id for d in stub.files})),
            addenda=tuple(sorted(set(stub.addenda))),
            listing=_listing(stub),
        )

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Snapshot:
        return cls(
            closing_at=data.get("closing_at"),
            status=data["status"],
            documents=tuple(data.get("documents", ())),
            addenda=tuple(data.get("addenda", ())),
            listing=data.get("listing"),
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            k: list(v) if isinstance(v, tuple) else v for k, v in asdict(self).items()
        }

    def fingerprint(self) -> str:
        return _digest(self.as_dict())


@dataclass(frozen=True)
class Verdict:
    tender_id: int
    portal: str
    seen: Seen
    snapshot: Snapshot
    closing_at: datetime | None
    changes: tuple[dict[str, Any], ...] = field(default=())
    pack_version: int | None = None  # set by `done` for the work it hands on

    @property
    def needs_documents(self) -> bool:
        return self.seen in (Seen.NEW, Seen.CHANGED)


Pipeline = Callable[[Verdict], None]


def tracked(portal: str) -> frozenset[str]:
    """The portal's keys of the evaluated tenders that are still open: a run looks at each of
    them, however long ago it was published."""
    evaluated = ProcessingLedger.objects.values("tender_id")
    return frozenset(
        TenderSource.objects.filter(
            portal=portal,
            tender_id__in=evaluated,
            tender__status=OPEN,
            tender__closing_at__gt=timezone.now(),
        ).values_list("portal_key", flat=True)
    )


def check(tender_id: int, stub: TenderStub) -> Verdict:
    """What tonight's list says about a recorded tender. Writes nothing."""
    snapshot = Snapshot.of(stub)
    before = _snapshots(tender_id).get(stub.portal)
    evaluated = ProcessingLedger.objects.filter(tender_id=tender_id).exists()
    if not evaluated:
        seen = Seen.CANCELLED if snapshot.status == CANCELLED else Seen.NEW
    elif before is None:
        seen = Seen.JOINED
    elif before == snapshot:
        seen = Seen.UNCHANGED
    elif snapshot.status == CANCELLED:
        seen = Seen.CANCELLED
    else:
        seen = Seen.CHANGED
    changes = _changes(before, snapshot) if before else ()
    return Verdict(tender_id, stub.portal, seen, snapshot, stub.close_at, changes)


def done(verdict: Verdict) -> Verdict | None:
    """Record the verdict once its files are downloaded. Returns the work for the pipeline, with
    its pack version, or None when there is nothing to process."""
    if verdict.seen == Seen.UNCHANGED:
        return None
    with transaction.atomic():
        entry = (
            ProcessingLedger.objects.select_for_update()
            .filter(tender_id=verdict.tender_id)
            .first()
        )
        if entry is None and verdict.seen == Seen.CANCELLED:
            return None  # never evaluated: nothing to say, nothing to stop
        snapshots = _snapshots(verdict.tender_id)
        before = snapshots.get(verdict.portal)
        snapshot = verdict.snapshot
        if verdict.needs_documents:
            snapshot = _obtained(verdict.portal, verdict.tender_id, snapshot)
            if before == snapshot:  # a file still missing: nothing new to evaluate
                return None
        snapshots[verdict.portal] = snapshot
        changes = _changes(before, snapshot) if before else ()
        verdict = replace(verdict, snapshot=snapshot, changes=changes)
        entry = _write(entry, verdict, _combined(snapshots))
        _queue_message(entry, verdict)
        audit.record(
            audit.Action.DECISION,
            actor=audit.SYSTEM,
            entity=ENTITY,
            entity_id=verdict.tender_id,
            tender_id=verdict.tender_id,
            details={
                "portal": verdict.portal,
                "seen": verdict.seen.value,
                "fingerprint": snapshot.fingerprint(),
                "snapshot": snapshot.as_dict(),
                "changes": list(changes),
                "pack_version": entry.evaluations,
            },
        )
    if not verdict.needs_documents:
        return None
    return replace(verdict, pack_version=entry.evaluations)


def soonest_first(verdicts: Iterable[Verdict]) -> list[Verdict]:
    """Processing order (§8.4): soonest closing first; no closing date last."""
    latest = datetime.max.replace(tzinfo=UTC)
    return sorted(verdicts, key=lambda v: v.closing_at or latest)


def not_built(verdict: Verdict) -> None:
    """Until the per-tender pipeline exists (FR-019 onwards), its start is only logged."""
    log_event(
        logger,
        "task.not_built",
        code="FR-019",
        tender_id=verdict.tender_id,
        seen=verdict.seen.value,
    )


# --- inside ---------------------------------------------------------------------------------------
def _write(
    entry: ProcessingLedger | None, verdict: Verdict, fingerprint: str
) -> ProcessingLedger:
    now = timezone.now()
    if entry is None:
        return ProcessingLedger.objects.create(
            tender_id=verdict.tender_id,
            fingerprint=fingerprint,
            first_evaluated_at=now,
            last_evaluated_at=now,
            evaluations=1,
        )
    entry.fingerprint = fingerprint
    fields = ["fingerprint"]
    if verdict.seen == Seen.CHANGED:
        entry.evaluations += 1
        entry.last_evaluated_at = now
        fields += ["evaluations", "last_evaluated_at"]
    entry.save(update_fields=fields)
    return entry


def _queue_message(entry: ProcessingLedger, verdict: Verdict) -> None:
    """UPDATED for a change, CANCELLED for a tender notified before; each only once. The senders
    (FR-032, FR-043) send UPDATED once the re-evaluation is done (§5.4.1)."""
    version = entry.evaluations
    if verdict.seen == Seen.CHANGED:
        template = UPDATED_MESSAGE
    elif verdict.seen == Seen.CANCELLED and entry.last_notified_pack_version:
        template = CANCELLED_MESSAGE
    else:
        return
    sent = Notification.objects.filter(tender_id=entry.pk, template=template)
    if template == UPDATED_MESSAGE:
        sent = sent.filter(payload__pack_version=version)
    if sent.exists():
        return
    Notification.objects.create(
        tender_id=entry.pk,
        template=template,
        status=QUEUED,
        payload={
            "pack_version": version,
            "portal": verdict.portal,
            "changes": list(verdict.changes),
        },
    )


def _snapshots(tender_id: int) -> dict[str, Snapshot]:
    """The last evaluated snapshot of each portal, from the audit log."""
    rows = AuditLog.objects.filter(
        action=audit.Action.DECISION, entity=ENTITY, entity_id=str(tender_id)
    ).order_by("id")
    found: dict[str, Snapshot] = {}
    for details in rows.values_list("details", flat=True):
        found[details["portal"]] = Snapshot.from_dict(details["snapshot"])
    return found


def _obtained(portal: str, tender_id: int, snapshot: Snapshot) -> Snapshot:
    """The snapshot without the files that could not be downloaded: they count as new again
    the next night, and are asked for then."""
    have = tuple(
        doc_id
        for doc_id in snapshot.documents
        if downloads.known(portal, downloads.PortalFile(tender_id, doc_id))
    )
    return replace(snapshot, documents=have)


def _changes(before: Snapshot, after: Snapshot) -> tuple[dict[str, Any], ...]:
    found: list[dict[str, Any]] = []
    if before.closing_at != after.closing_at:
        found.append(
            {
                "what": "closing_at",
                "before": before.closing_at,
                "after": after.closing_at,
            }
        )
    for name in ("addenda", "documents"):
        old, new = getattr(before, name), getattr(after, name)
        added = [i for i in new if i not in old]
        removed = [i for i in old if i not in new]
        if added or removed:
            change: dict[str, Any] = {"what": name}
            change |= {"added": added} if added else {}
            change |= {"removed": removed} if removed else {}
            found.append(change)
    if before.status != after.status:
        found.append({"what": "status", "before": before.status, "after": after.status})
    if before.listing != after.listing:
        found.append({"what": "listing"})
    return tuple(found)


def _combined(snapshots: Mapping[str, Snapshot]) -> str:
    """The ledger's one fingerprint for a tender listed on one portal or both."""
    if len(snapshots) == 1:
        return next(iter(snapshots.values())).fingerprint()
    return _digest({portal: s.fingerprint() for portal, s in snapshots.items()})


def _listing(stub: TenderStub) -> str | None:
    """e-GP shows no files in its list, and numbers neither notices nor files: its list row and
    notice stand for them. None for PPIP, whose list names every file."""
    if stub.portal != "EGP":
        return None
    row = {
        k: v for k, v in (stub.raw.get("list") or {}).items() if k not in LIST_COUNTERS
    }
    return _digest({"list": row, "notice": stub.raw.get("notice")})


def _digest(value: object) -> str:
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(text.encode()).hexdigest()


def _utc(moment: datetime | None) -> str | None:
    return moment.astimezone(UTC).isoformat() if moment else None
