"""Where a fact was read, and which source is stronger (blueprint §7.1 "Which source wins")."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from tenderscout.documents.forms import MARK_SCORE
from tenderscout.documents.packs import DocType, Origin


class SourceKind(StrEnum):
    """`tender_fact.source_kind`."""

    ADDENDUM = "ADDENDUM"
    PORTAL_NOTICE = "PORTAL_NOTICE"
    EGP_COVER = "EGP_COVER"
    TDS = "TDS"
    INVITATION = "INVITATION"
    MARK_SCORE = "MARK_SCORE"
    TECH_EVAL_FORM = "TECH_EVAL_FORM"
    TOR = "TOR"  # also the entity's own specification
    SECTION_III = "SECTION_III"
    SCC = "SCC"
    TENDER_DOCUMENT = "TENDER_DOCUMENT"  # a part that is none of the others
    TEMPLATE = "TEMPLATE"  # standard text: PPRA files, instructions, general conditions


NAMES = {
    SourceKind.ADDENDUM: "addendum",
    SourceKind.PORTAL_NOTICE: "portal notice",
    SourceKind.EGP_COVER: "e-GP cover page",
    SourceKind.TDS: "tender data sheet",
    SourceKind.INVITATION: "invitation to tender",
    SourceKind.MARK_SCORE: "Mark & Score workbook",
    SourceKind.TECH_EVAL_FORM: "technical evaluation form",
    SourceKind.TOR: "terms of reference",
    SourceKind.SECTION_III: "evaluation criteria (Section III)",
    SourceKind.SCC: "special conditions of contract",
    SourceKind.TENDER_DOCUMENT: "tender document",
    SourceKind.TEMPLATE: "standard template text",
}

_K = SourceKind


def _order(*strongest_first: SourceKind) -> tuple[SourceKind, ...]:
    """The blueprint's order. The sources it does not name come after those it does, and the
    template text is always last."""
    others = (
        k for k in SourceKind if k not in strongest_first and k is not _K.TEMPLATE
    )
    return (*strongest_first, *others, _K.TEMPLATE)


# Dates, and every fact the blueprint gives no order for.
_GENERAL = _order(_K.ADDENDUM, _K.PORTAL_NOTICE, _K.TDS, _K.INVITATION)
_METHOD = _order(_K.ADDENDUM, _K.PORTAL_NOTICE, _K.EGP_COVER, _K.TDS, _K.INVITATION)
_SCORING = _order(_K.ADDENDUM, _K.MARK_SCORE, _K.TECH_EVAL_FORM, _K.TOR, _K.SECTION_III)
_SCOPE = _order(_K.ADDENDUM, _K.TOR, _K.SECTION_III)
_ORDERS = {
    "method": _METHOD,
    "reserved_group": _METHOD,
    "passmark": _SCORING,
    "marks_total": _SCORING,
    "score_total": _SCORING,
    "evaluation_method": _SCORING,
    "weight_technical": _SCORING,
    "weight_financial": _SCORING,
    "scope": _SCOPE,
}


def precedence(key: str, source: SourceKind) -> int:
    """`tender_fact.precedence`: 1 is the strongest."""
    return _ORDERS.get(key, _GENERAL).index(source) + 1


_BY_FORM = {MARK_SCORE: _K.MARK_SCORE, "TECH_EVAL": _K.TECH_EVAL_FORM}
_BY_TYPE = {
    DocType.ADDENDUM: _K.ADDENDUM,
    DocType.NOTICE: _K.INVITATION,
    DocType.TOR: _K.TOR,
}
# Section titles as `documents.headings` stores them.
_BY_SECTION = {
    "Invitation to Tender": _K.INVITATION,
    "Tender Data Sheet": _K.TDS,
    "Evaluation and Qualification Criteria": _K.SECTION_III,
    "Terms of Reference": _K.TOR,
    "Technical Specifications": _K.TOR,
    "Schedule of Requirements": _K.TOR,
    "Special Conditions of Contract": _K.SCC,
    "Instructions to Tenderers": _K.TEMPLATE,
    "General Conditions of Contract": _K.TEMPLATE,
}


def source_kind(document: Any, *, section: str | None, page: int | None) -> SourceKind:
    """The source of a passage, from its `document` row and its chunk's section and page."""
    if document.form_id in _BY_FORM:
        return _BY_FORM[document.form_id]
    if document.origin == Origin.PPRA_TEMPLATE:
        return _K.TEMPLATE
    if document.doc_type in _BY_TYPE:
        return _BY_TYPE[document.doc_type]
    generated = document.origin == Origin.EGP_GENERATED
    if generated and document.doc_type == DocType.TENDER_DOCUMENT and page == 1:
        return _K.EGP_COVER
    return _BY_SECTION.get(section or "", _K.TENDER_DOCUMENT)
