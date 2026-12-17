"""00_README.html: portal link, notice fields, key dates, verdict and document register (§13.6)."""

from __future__ import annotations

from dataclasses import dataclass

from tenderscout.db.models import EligibilityAssessment, Tender
from tenderscout.facts import alert_dates, deadlines
from tenderscout.facts.display import board_text
from tenderscout.packs.notice import Field, Notice
from tenderscout.packs.page import render, template
from tenderscout.packs.register import Register

PPIP_LIST = "https://tenders.go.ke/tenders"
EGP_LIST = "https://egpkenya.go.ke"
_FIELDS = {
    "Title": "title", "Reference": "tender_ref", "Procuring entity": "pe",
    "Category": "category", "Method": "method", "Status": "status",
    "Reserved for": "agpo_group", "Envelopes": "envelope_type",
    "Technical evaluation": "tech_eval_method", "Bid validity (days)": "bid_validity_days",
    "Tender security": "tender_security_text",
    "Performance security": "performance_security_text",
    "Submission": "submission_method", "Submission venue": "submission_venue",
}  # fmt: skip
_DATES = {
    "Published": "published_at", "Clarification deadline": "clarification_deadline",
    "Pre-bid meeting": "pre_bid_meeting_at", "Site visit": "site_visit_at",
    "Opening": "opening_at",
}  # fmt: skip


@dataclass(frozen=True)
class Link:
    url: str
    how: str


def words(code: str) -> str:
    """ELIGIBLE_WITH_GAPS as "Eligible with gaps"."""
    return code.replace("_", " ").capitalize()


def readme(
    tender: Tender, version: int, register: Register, notices: list[Notice]
) -> str:
    assessments = EligibilityAssessment.objects.filter(tender=tender).order_by("-id")
    assessment = assessments.first()
    verdict = assessment.verdict if assessment else None
    return render(
        "readme.html",
        tender=tender,
        version=version,
        links=[portal_link(tender, notice) for notice in notices],
        verdict=words(verdict) if verdict else "Not assessed yet",
        summary=assessment.summary if assessment else None,
        dates=key_dates(tender),
        fields=tender_fields(tender),
        register=register,
        row=template("register_row.html"),
        notices=notices,
    )


def portal_link(tender: Tender, notice: Notice) -> Link:
    """An e-GP address holds a token and may not open later (§14.5), and PPIP gives none, so
    each link comes with the way to find the tender."""
    if notice.portal == "PPIP":
        return Link(PPIP_LIST, f"search for {tender.tender_ref or tender.title}")
    url = notice.url if (notice.url or "").startswith("https://") else None
    how = f"Tender ID {notice.portal_key}"
    if not notice.portal_key.isdigit():  # given by hand, without its Tender ID
        how = str(tender.tender_ref)
    return Link(url or EGP_LIST, f"Tenders → Active → search by {how}")


def key_dates(tender: Tender) -> list[Field]:
    """Closing as the board and the alerts give it: the earliest until a person confirms."""
    [closing] = deadlines([tender.pk])
    text = closing.text
    if closing.conflict:
        text += " (the sources disagree: this is the earliest)"
    found = [("Closing", text)]
    for label, key in _DATES.items():
        at = alert_dates([tender.pk], key).get(tender.pk) or getattr(tender, key)
        if at:
            found.append((label, board_text(at)))
    return found


def tender_fields(tender: Tender) -> list[Field]:
    values = {label: getattr(tender, name) for label, name in _FIELDS.items()}
    values["Procuring entity"] = tender.pe.name if tender.pe else None
    return [(k, str(v)) for k, v in values.items() if v not in (None, "")]
