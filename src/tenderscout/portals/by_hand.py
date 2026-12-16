"""The "added by hand" mark of a tender that came by manual intake (§3.1.1, FR-080).

`tender_source` has no column for it, so it is kept in `raw_json`, next to the portal's own record:

    source: "manual"
    manual: intakes: a list of (at, supplied_by, files: their SHA-256)
            seen_by_adapter_at: a time, or null

`store_tender` carries it over when the adapter writes the portal's record (ADR 0033).
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from django.utils import timezone

from tenderscout.db.models import TenderSource

PORTAL = "EGP"
SOURCE = "manual"
REF_KEY = "ref:"  # starts portal_key until the numeric Tender ID is known


@dataclass(frozen=True)
class ManualMark:
    """What the email and the Deadline Board show: having one means "added by hand"."""

    supplied_by: tuple[str, ...]  # roles or short handles, each once, first one first
    first_at: datetime
    last_at: datetime
    seen_by_adapter_at: datetime | None  # when the adapter first recorded it too


def manual_mark(tender_id: int) -> ManualMark | None:
    """The tender's mark, or None when no file of it was supplied by hand."""
    source = TenderSource.objects.filter(
        tender_id=tender_id, portal=PORTAL, raw_json__source=SOURCE
    ).first()
    if source is None:
        return None
    manual = source.raw_json["manual"]
    times = [datetime.fromisoformat(i["at"]) for i in manual["intakes"]]
    seen = manual["seen_by_adapter_at"]
    return ManualMark(
        supplied_by=tuple(dict.fromkeys(i["supplied_by"] for i in manual["intakes"])),
        first_at=min(times),
        last_at=max(times),
        seen_by_adapter_at=datetime.fromisoformat(seen) if seen else None,
    )


def normalise_ref(reference: str) -> str:
    """Upper-case, no spaces or punctuation (§6.2.4)."""
    return re.sub(r"[\W_]+", "", reference).upper()


def reference_key(normalised: str) -> str:
    return REF_KEY + normalised


def is_marked(source: TenderSource) -> bool:
    return bool(source.raw_json) and source.raw_json.get("source") == SOURCE


def add_intake(source: TenderSource, supplied_by: str, files: Sequence[str]) -> None:
    """Add one intake to the mark of a source row (not saved here). `files`: their SHA-256."""
    raw = dict(source.raw_json or {})
    manual = raw.get("manual")
    if manual is None:  # a row with no mark yet is the adapter's, or new
        seen = source.last_seen_at
        manual = {
            "intakes": [],
            "seen_by_adapter_at": seen.isoformat() if seen else None,
        }
    entry = {
        "at": timezone.now().isoformat(),
        "supplied_by": supplied_by,
        "files": list(files),
    }
    raw["source"] = SOURCE
    raw["manual"] = dict(manual, intakes=[*manual["intakes"], entry])
    source.raw_json = raw


def with_mark(source: TenderSource, record: Mapping[str, Any]) -> dict[str, Any]:
    """The adapter's new `record` for the row, with the mark the row already has."""
    if not is_marked(source):
        return dict(record)
    manual = dict(source.raw_json["manual"])
    if manual["seen_by_adapter_at"] is None:
        manual["seen_by_adapter_at"] = timezone.now().isoformat()
    return dict(record, source=SOURCE, manual=manual)


def waiting_for_id(portal: str, reference: str | None) -> TenderSource | None:
    """The row of a tender supplied with this reference but no Tender ID, locked."""
    normalised = normalise_ref(reference or "")
    if portal != PORTAL or not normalised:
        return None
    return (
        TenderSource.objects.select_for_update()
        .filter(portal=PORTAL, portal_key=reference_key(normalised))
        .first()
    )
