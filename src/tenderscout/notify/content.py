"""Everything the body of the tender e-mail shows (§14.5): reading it is reading the tender on the
portal. The earlier steps made each piece; here they are only put together."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import groupby

from django.conf import settings
from django.utils import timezone

from tenderscout.checklists.tender import TenderChecklist, compare
from tenderscout.db.models import Document, EligibilityAssessment, Tender
from tenderscout.eligibility import Estimate, Notice, notice_for
from tenderscout.eligibility.score_text import how_to_raise
from tenderscout.facts import email_section
from tenderscout.facts.email import Section
from tenderscout.methods.store import method_note
from tenderscout.notify.subject import score_text
from tenderscout.packs import Bundle
from tenderscout.packs.names import last_part
from tenderscout.packs.notice import Field, notices
from tenderscout.packs.notice import Notice as PortalNotice
from tenderscout.packs.register import Register
from tenderscout.packs.requirements import Line, requirement_lines
from tenderscout.packs.summary import Link, key_dates, portal_link, tender_fields
from tenderscout.portals.by_hand import manual_mark
from tenderscout.submission import BoxLine, how_to_submit_box
from tenderscout.triage.store import triage_notes

TOP_GAPS = 5


@dataclass(frozen=True)
class Cited:
    text: str
    source: str = ""
    quote: str = ""


@dataclass(frozen=True)
class Scored:
    text: str  # `Estimate.as_text`
    raise_it: list[str]
    greyed: bool  # only what it would be once the mandatory gaps are closed


@dataclass(frozen=True)
class Content:
    tender: Tender
    version: int
    verdict: str
    notice: Notice  # how the verdict is marked
    score: str
    method: str
    reasons: list[str]
    more_reasons: int
    by_hand: str | None
    box: list[Cited]
    checklist: TenderChecklist
    scores: list[Scored]
    links: list[Link]
    dates: list[Field]
    fields: list[Field]
    portals: list[PortalNotice]
    register: Register
    facts: Section
    notes: list[str]
    stages: list[tuple[str, list[Line]]]
    gaps: list[Line]


def read_content(
    tender: Tender, bundle: Bundle, estimates: Sequence[Estimate]
) -> Content:
    """Call after `estimate`, which makes the verdict, and `build_bundle`."""
    assessment = EligibilityAssessment.objects.filter(tender=tender).latest("id")
    verdict = str(assessment.verdict)
    reasons = (assessment.summary or "").splitlines()
    lines = requirement_lines(tender, bundle.register)
    portals = notices(tender)
    return Content(
        tender=tender,
        version=int(bundle.row.version),
        verdict=verdict,
        notice=notice_for(verdict),
        score=score_text(estimates),
        method=_method(tender),
        reasons=reasons[:TOP_GAPS],
        more_reasons=len(reasons[TOP_GAPS:]),
        by_hand=by_hand_text(tender.pk),
        box=_box(tender, bundle.register),
        checklist=compare(tender.pk),
        scores=[Scored(e.as_text(), how_to_raise(e), e.greyed) for e in estimates],
        links=[portal_link(tender, notice) for notice in portals],
        dates=key_dates(tender),
        fields=tender_fields(tender),
        portals=[notice for notice in portals if notice.record],
        register=bundle.register,
        facts=email_section(tender.pk),
        notes=[
            note for note in (method_note(tender.pk), *triage_notes(tender.pk)) if note
        ],
        stages=[(k, list(rows)) for k, rows in groupby(lines, lambda one: one.stage)],
        gaps=[one for one in lines if one.gap],
    )


def _method(tender: Tender) -> str:
    """The short label and the name of the method (§9.7)."""
    method = settings.TENDERSCOUT_CONFIG.methods.methods.get(tender.method_code)
    return f"{method.label}: {method.name}" if method else "not known"


def by_hand_text(tender_id: int) -> str | None:
    mark = manual_mark(tender_id)
    if mark is None:
        return None
    day = timezone.localtime(mark.last_at)
    return (
        f"Files supplied by {', '.join(mark.supplied_by)}, last on"
        f" {day.day} {day:%b %Y}. The bot did not download them from the portal."
    )


def _box(tender: Tender, register: Register) -> list[Cited]:
    lines = how_to_submit_box(tender.pk)
    ids = {line.cite.document_id for line in lines if line.cite}
    documents = Document.objects.in_bulk([pk for pk in ids if pk is not None])
    return [_cited(line, documents, register) for line in lines]


def _cited(line: BoxLine, documents: dict[int, Document], register: Register) -> Cited:
    cite = line.cite
    if cite is None:
        return Cited(line.text)
    document = documents.get(cite.document_id) if cite.document_id else None
    place = [f"p. {cite.page}"] if cite.page else []
    if document is None:
        return Cited(line.text, ", ".join(["the portal's notice", *place]), cite.quote)
    entry = register.find(document.sha256)
    name = last_part(entry.name) if entry else document.title or "document"
    label = f"{entry.label} " if entry and entry.label else ""
    return Cited(line.text, ", ".join([f"{label}«{name}»", *place]), cite.quote)
