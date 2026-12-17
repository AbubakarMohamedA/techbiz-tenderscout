"""Cells of a row that need the tender only (§14.7): how to submit it, the tender security, and our
registration with its entity."""

from __future__ import annotations

from typing import Any

from tenderscout.db.models import PeRegistration, Tender
from tenderscout.notify.subject import short
from tenderscout.packs.summary import words
from tenderscout.submission import Channel

_CHANNELS = {
    Channel.EGP: "e-GP",
    Channel.PHYSICAL: "Physical",
    Channel.EMAIL: "Email",
    Channel.MIXED: "Mixed",
}


def is_on_paper(tender: Tender) -> bool:
    return tender.submission_method in (Channel.PHYSICAL, Channel.MIXED)


def submission(tender: Tender) -> str:
    method: Any = tender.submission_method
    if method not in _CHANNELS:
        return "not known yet"
    venue = short(tender.submission_venue or "")
    name = _CHANNELS[Channel(method)]
    return f"{name}: {venue}" if venue and is_on_paper(tender) else name


def security(tender: Tender) -> str:
    if tender.tender_security_amount:
        return f"KES {tender.tender_security_amount.normalize():,f}"
    return short(tender.tender_security_text or "") or "None stated"


def registration(tender: Tender) -> str:
    """Our status with the entity (§9.5, §11.7)."""
    if not (tender.is_invitation_only or tender.is_registration_call):
        return ""
    rows = PeRegistration.objects.filter(pe=tender.pe) if tender.pe else None
    row = rows.order_by("-updated_at", "-id").first() if rows is not None else None
    if row is None or not row.status:
        return "not recorded"
    until = f", valid to {row.valid_to:%d %b %Y}" if row.valid_to else ""
    return f"{words(row.status)}{until}"
