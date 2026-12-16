"""What a portal's list shows of a tender, as the read-once ledger compares it (§8.4, ADR 0036).

The fingerprint is the sha256 of the closing date, the portal's ids of the tender's files and
addenda, and the status. e-GP's list shows no files, so its row and the notice stand in for them.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any

from tenderscout.portals.types import TenderStub

OPEN, CANCELLED = "OPEN", "CANCELLED"
LIST_COUNTERS = frozenset({"totalCount"})  # e-GP repeats the tab's total in every row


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


def changes(before: Snapshot, after: Snapshot) -> tuple[dict[str, Any], ...]:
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


def combined(snapshots: Mapping[str, Snapshot]) -> str:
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
