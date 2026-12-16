"""Template files a person has reviewed (FR-071, §5.4.2, ADR 0015).

A file with exactly the bytes of a reviewed template needs no reading by Claude: `reviewed_result`
gives what the person approved. One changed character makes another file, which is not known. For
those, and for e-GP's filled-in documents, `changes_from` finds the lines that differ.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any

from django.db import transaction
from django.db.models import Q

from tenderscout.audit import SYSTEM, Action, record
from tenderscout.db.models import Document, KnownTemplate
from tenderscout.documents.packs import DocFamily
from tenderscout.documents.process import read_stored
from tenderscout.documents.sections import Line
from tenderscout.documents.text import Page

# In known_template.result: the template's own text, as [page, line] pairs.
_LINES = "lines"
_FOOTER = re.compile(  # other page numbers on it are not a difference
    r"This document has been generated electronically .* Page \d+ of \d+", re.IGNORECASE
)


@dataclass(frozen=True)
class Changes:
    added: list[Line]  # in the document only, with the document's page
    missing: list[Line]  # in the template only, with the template's page


def known_templates(hashes: Sequence[str]) -> dict[str, KnownTemplate]:
    """The reviewed templates among these SHA-256 values. Without a reviewer none is known."""
    unreviewed = Q(reviewed_by=None) | Q(reviewed_by="")
    found = KnownTemplate.objects.filter(sha256__in=hashes).exclude(unreviewed)
    return {str(template.sha256): template for template in found}


def reviewed_result(document: Any) -> dict[str, Any] | None:
    """What a person approved for exactly this file, or None: then it has to be read."""
    template = document.template
    if template is None or not template.reviewed_by:
        return None
    return {k: v for k, v in (template.result or {}).items() if k != _LINES}


def approve_template(
    document: Any,
    *,
    name: str,
    reviewed_by: str,
    doc_family: str | None = None,
    result: Mapping[str, Any] | None = None,
) -> KnownTemplate:
    """Record a person's review of this file: `result` holds its requirements and form fields.
    Every stored copy is linked to it, and its lines are kept for `changes_from`."""
    reviewer = reviewed_by.strip()
    if not reviewer or reviewer == SYSTEM:
        raise ValueError("a template is approved by a person: give a name")
    if doc_family is not None and doc_family not in DocFamily:
        raise ValueError(f"the family must be one of {', '.join(DocFamily)}")
    lines = [[line.page, line.text] for line in _lines(read_stored(document).pages)]
    with transaction.atomic():
        template, _ = KnownTemplate.objects.update_or_create(
            sha256=document.sha256,
            defaults={
                "name": name,
                "doc_family": doc_family,
                "reviewed_by": reviewer,
                "result": {**(result or {}), _LINES: lines},
            },
        )
        Document.objects.filter(sha256=document.sha256).update(template=template)
        record(
            Action.REGISTER_CHANGE,
            actor=reviewer,
            entity="known_template",
            entity_id=template.pk,
            details={"name": name, "sha256": document.sha256},
        )
    return template


def changes_from(template: KnownTemplate, pages: Sequence[Page]) -> Changes:
    """Compare a document with a reviewed template, line by line and in order."""
    old = [Line(page, text) for page, text in (template.result or {}).get(_LINES, [])]
    new = _lines(pages)
    added: list[Line] = []
    missing: list[Line] = []
    matcher = SequenceMatcher(None, [_key(x) for x in old], [_key(x) for x in new])
    for what, old_from, old_to, new_from, new_to in matcher.get_opcodes():
        if what != "equal":
            missing += old[old_from:old_to]
            added += new[new_from:new_to]
    return Changes(added, missing)


def _lines(pages: Sequence[Page]) -> list[Line]:
    return [
        Line(page.number, text)
        for page in pages
        for text in page.text.split("\n")
        if text.strip() and not _FOOTER.fullmatch(" ".join(text.split()))
    ]


def _key(line: Line) -> str:
    """Spacing and joined letters (ﬁ) depend on the PDF, not on the words."""
    return " ".join(unicodedata.normalize("NFKC", line.text).split())
