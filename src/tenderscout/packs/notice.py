"""The portal's notice: the saved page, the captured data, and the data in words (§13.6, §14.5)."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from common.storage import ObjectStore
from tenderscout.db.models import Tender, TenderSource
from tenderscout.documents.programs import convert
from tenderscout.packs.page import render
from tenderscout.packs.register import Register, fetch
from tenderscout.portals import by_hand

# In the document register, or the portal's own housekeeping. The JSON file has them all.
_NOT_SHOWN = frozenset({"documents", "created_at", "updated_at", "deleted_at", "pivot"})
_EMPTY: tuple[Any, ...] = (None, "", "-", [], {})
_WORDS = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|_")

type Field = tuple[str, str]


@dataclass(frozen=True)
class Notice:
    portal: str
    portal_key: str
    url: str | None
    record: dict[str, Any]  # what the portal's list and notice gave; empty: by hand

    @property
    def fields(self) -> list[Field]:
        return list(_fields(self.record))


def notices(tender: Tender) -> list[Notice]:
    """One per portal, the one that recorded the tender first."""
    sources = TenderSource.objects.filter(tender=tender).order_by("first_seen_at", "pk")
    newest = {source.portal: source for source in sources}
    return [
        Notice(s.portal, s.portal_key, s.portal_url, _record(s))
        for s in newest.values()
    ]


def notice_files(
    notice: Notice, register: Register, title: str, store: ObjectStore, folder: Path
) -> list[tuple[str, Path]]:
    """The notice as PDF and JSON: name and file. PPIP has no notice page that the bot opens
    (ADR 0031), so there the PDF is made from the captured data and says so."""
    files: list[tuple[str, Path]] = []
    name = f"Notice_{notice.portal}"
    page = next((e for e in register.notices if e.portal == notice.portal), None)
    if page and page.document:
        files.append((f"{name}.pdf", fetch(store, page.document, page.name, folder)))
    elif notice.record:
        html = folder / f"{name}.html"
        html.write_text(
            render("notice.html", title=title, notice=notice), encoding="utf-8"
        )
        files.append((f"{name}.pdf", convert(html, "pdf", folder)))
    if notice.record:
        data = folder / f"{name}.json"
        text = json.dumps(notice.record, ensure_ascii=False, indent=2)
        data.write_text(text, encoding="utf-8")
        files.append((f"{name}.json", data))
    return files


def _record(source: TenderSource) -> dict[str, Any]:
    raw = dict(source.raw_json or {})
    if by_hand.is_marked(source):  # who gave the files is ours, not the portal's
        raw.pop("source")
        raw.pop("manual", None)
    return raw


def _fields(value: Any, label: str = "") -> Iterator[Field]:
    """Every filled-in field as a label and a text: {"pe": {"name": ...}} is "Pe: name"."""
    if value in _EMPTY:
        return
    if isinstance(value, dict):
        # The notice's own fields first, then what hangs under it, such as the entity.
        for key, inner in sorted(
            value.items(), key=lambda kv: isinstance(kv[1], dict | list)
        ):
            if key not in _NOT_SHOWN:
                words = _WORDS.sub(" ", key).lower()
                yield from _fields(
                    inner, f"{label}: {words}" if label else words.capitalize()
                )
    elif isinstance(value, list):
        if not any(isinstance(one, dict | list) for one in value):
            yield label, ", ".join(str(one) for one in value)
            return
        for number, one in enumerate(value, start=1):
            yield from _fields(one, f"{label} {number}" if len(value) > 1 else label)
    elif isinstance(value, bool):
        yield label, "yes" if value else "no"
    else:
        yield label, str(value)
