"""What an e-GP notice says, in the database: the tender's own columns, and its dates, category and
method as facts whose source is the notice page (§7.1).

The notice page is the main source of the closing date: 7 of 15 sample packs never state it. A
notice without one is flagged with an open question, and the tender is kept.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import replace
from datetime import datetime
from typing import Any, NamedTuple

from django.db import transaction

from tenderscout.db.models import (
    Document,
    OpenQuestion,
    SourceCitation,
    Tender,
    TenderFact,
    TenderSource,
)
from tenderscout.portals.egp.parse import (
    CATEGORY_LABEL,
    CLARIFICATION_LABEL,
    CLOSING_LABEL,
    METHOD_LABEL,
    OPENING_LABEL,
    PORTAL,
    Notice,
    NoticeRead,
)
from tenderscout.portals.types import TenderStub

SOURCE_KIND = "PORTAL_NOTICE"
PRECEDENCE = 2  # §7.1: only an addendum is stronger, for dates and for the method
CLOSING = "closing_at"


def with_notice(stub: TenderStub, read: NoticeRead) -> TenderStub:
    """The listed tender, corrected and completed by its notice."""
    notice = read.notice
    return replace(
        stub,
        title=notice.title,
        tender_ref=notice.tender_ref or stub.tender_ref,
        category=notice.category or stub.category,
        category_id=notice.category_id or stub.category_id,
        method=notice.method or stub.method,
        published_at=notice.advertised_at,
        close_at=notice.closing_at or stub.close_at,
        raw={**stub.raw, "notice": read.record},
        description=notice.description,
    )


def notice_version(stub: TenderStub) -> str:
    """Changes when anything in the notice changes: e-GP numbers neither notices nor files."""
    text = json.dumps(stub.raw["notice"], sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def store_notice(
    tender_id: int,
    notice: Notice,
    shown: Mapping[str, str],
    document: Document,
) -> None:
    """After `store_tender`: the columns only a notice fills, the facts and the flag.
    `document` is the saved notice page and `shown` its labels and values."""
    with transaction.atomic():
        Tender.objects.filter(pk=tender_id).update(**_columns(notice))
        TenderSource.objects.filter(tender_id=tender_id, portal=PORTAL).update(
            portal_url=document.source_url
        )
        for fact in _facts(notice):
            _store_fact(tender_id, fact, document, shown.get(fact.label))
        _flag_closing(tender_id, notice.closing_at)


def _columns(notice: Notice) -> dict[str, Any]:
    group = notice.reservation_group if notice.reservation else None
    return {
        "clarification_deadline": notice.clarification_until,
        "opening_at": notice.opening_at,
        "pre_bid_meeting_at": notice.pre_bid_at,
        "bid_validity_days": notice.bid_validity_days,
        "envelope_type": notice.opening_level,
        "tech_eval_method": notice.technical_evaluation,
        "is_agpo": None if notice.reservation is None else group == "AGPO",
        "agpo_group": ", ".join(notice.reservation_categories or ()) or None,
        "tender_security_text": _security(
            notice.tender_security, notice.tender_security_amount
        ),
        "performance_security_text": _security(
            notice.performance_security,
            f"{notice.performance_security_percent:g}%"
            if notice.performance_security_percent is not None
            else None,
        ),
    }


def _security(applicable: bool | None, size: str | None) -> str | None:
    if applicable is None:
        return None
    if not applicable:
        return "Not applicable"
    return f"Applicable: {size}" if size else "Applicable"


class _Fact(NamedTuple):
    key: str  # named as the tender's column
    value: str | None
    label: str  # what the page calls it


def _facts(notice: Notice) -> tuple[_Fact, ...]:
    return (
        _Fact(CLOSING, _iso(notice.closing_at), CLOSING_LABEL),
        _Fact("opening_at", _iso(notice.opening_at), OPENING_LABEL),
        _Fact(
            "clarification_deadline",
            _iso(notice.clarification_until),
            CLARIFICATION_LABEL,
        ),
        _Fact("category", notice.category, CATEGORY_LABEL),
        _Fact("method", notice.method, METHOD_LABEL),
    )


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _store_fact(
    tender_id: int, fact: _Fact, document: Document, shown: str | None
) -> None:
    """One fact per key from this source, with its newest value. Which source counts is decided
    later (FR-072), so `is_chosen` is left alone."""
    row, _ = TenderFact.objects.update_or_create(
        tender_id=tender_id,
        lot_no="ALL",
        key=fact.key,
        source_kind=SOURCE_KIND,
        defaults={
            "value": fact.value,
            "state": "STATED" if fact.value else "NOT_STATED",
            "precedence": PRECEDENCE,
        },
    )
    SourceCitation.objects.filter(fact=row).delete()
    if fact.value and shown:
        SourceCitation.objects.create(
            fact=row,
            document=document,
            snippet=f"{fact.label} : {shown}",
            match="EXACT",
        )


def _flag_closing(tender_id: int, closing_at: datetime | None) -> None:
    flag = {"tender_id": tender_id, "kind": "MISSING", "fact_key": CLOSING}
    if closing_at is not None:
        OpenQuestion.objects.filter(**flag, status="OPEN").update(status="ANSWERED")
    elif not OpenQuestion.objects.filter(**flag, status="OPEN").exists():
        question = "The e-GP notice page gives no closing date. When does it close?"
        OpenQuestion.objects.create(**flag, question=question)
