"""The summary card of a tender: the e-mail of §14.5, condensed (§14.3, Appendix D). It is read from
the database alone, so `/tender` shows the same card as the alert."""

from __future__ import annotations

import datetime as dt
from urllib.parse import urlsplit

from django.conf import settings
from django.utils import timezone

from tenderscout.db.models import (
    EligibilityAssessment,
    Tender,
    TenderDecision,
    TenderScore,
)
from tenderscout.eligibility import notice_for
from tenderscout.eligibility.score_text import shown
from tenderscout.eligibility.verdict import ALL_LOTS
from tenderscout.facts import alert_dates, email_section
from tenderscout.methods.store import method_note
from tenderscout.notify.content import TOP_GAPS, by_hand_text
from tenderscout.notify.subject import NO_REFERENCE, one_line
from tenderscout.packs.notice import notices
from tenderscout.packs.summary import key_dates, portal_link
from tenderscout.submission import how_to_submit_box
from tenderscout.telegram.api import Button, Buttons
from tenderscout.telegram.messages import decision_buttons
from tenderscout.triage.store import triage_notes

NOT_ASSESSED = "NOT ASSESSED YET"
UNDECIDED = "Undecided"


def card(tender: Tender) -> str:
    assessment = EligibilityAssessment.objects.filter(tender=tender).last()
    verdict = assessment.verdict if assessment else None
    reasons = (assessment.summary or "").splitlines() if assessment else []
    notice = notice_for(verdict) if verdict else None
    more = len(reasons) - TOP_GAPS
    lines = [
        f"{notice.label if notice else NOT_ASSESSED} · {score_line(tender.pk)}",
        f"{one_line(tender.tender_ref or '') or NO_REFERENCE} · {one_line(tender.title)}",
        _who(tender),
        *_dates(tender),
        *(line.text for line in how_to_submit_box(tender.pk)[:1]),
        f"Decision: {decision_text(tender.pk)}",
        "",
        *([notice.sentence] if notice else []),
        *(f"- {one_line(reason)}" for reason in reasons[:TOP_GAPS]),
        *([f"{more} more: /gaps {tender.pk}"] if more > 0 else []),
        *_notes(tender.pk),
    ]
    return "\n".join(lines).strip()


def card_buttons(tender: Tender) -> Buttons:
    """The portal's button only when there is an address that Telegram accepts."""
    first = [
        *decision_buttons(tender.pk),
        Button("👀 Watch", f"watch:{tender.pk}"),
    ]
    second = [Button("📄 Pack", f"pack:{tender.pk}")]
    links = [portal_link(tender, notice).url for notice in notices(tender)]
    second += [
        Button("🔗 Open on portal", url=url) for url in links if _is_address(url)
    ]
    return [first, second]


def score_line(tender_id: int) -> str:
    """Of the last estimate; the best lot when there are several."""
    rows = TenderScore.objects.filter(tender_id=tender_id)
    last = rows.order_by("-computed_at").first()
    same_run = rows.filter(computed_at=last.computed_at) if last else rows.none()
    scored = [(r.technical_estimate, r) for r in same_run if r.technical_estimate]
    if not scored:
        return "Estimated score: none"
    score, best = max(scored, key=lambda pair: pair[0])
    lot = "" if best.lot == ALL_LOTS else f" (lot {one_line(best.lot)})"
    mark = f" (pass mark {best.pass_mark.normalize():f})" if best.pass_mark else ""
    return f"Estimated score {shown(score, best.pass_mark)}{lot}{mark}"


def decision_text(tender_id: int) -> str:
    """The newest one. An automatic Watch says so (§11.8)."""
    rows = TenderDecision.objects.filter(tender_id=tender_id)
    return decision_words(rows.order_by("decided_at", "id").last())


def decision_words(last: TenderDecision | None) -> str:
    if last is None or not last.decision:
        return UNDECIDED
    auto = " (auto)" if last.decided_by == "AUTO" else ""
    return f"{last.decision.capitalize()}{auto}"


def time_left(at: dt.datetime) -> str:
    """`8 d 23 h`, or `3 h 5 min` on the last day."""
    minutes = int((at - timezone.now()).total_seconds() // 60)
    if minutes <= 0:
        return "closed"
    hours, days = minutes // 60, minutes // (24 * 60)
    if days:
        return f"{days} d {hours % 24} h left"
    return f"{hours} h {minutes % 60} min left"


def _who(tender: Tender) -> str:
    method = settings.TENDERSCOUT_CONFIG.methods.methods.get(tender.method_code)
    known = [
        one_line(tender.pe.name) if tender.pe else None,
        one_line(tender.category or ""),
        f"{method.label}: {method.name}" if method else None,
    ]
    return " · ".join(part for part in known if part) or "Entity not given"


def _dates(tender: Tender) -> list[str]:
    lines = [f"{label}: {value}" for label, value in key_dates(tender)]
    closing = alert_dates([tender.pk]).get(tender.pk)
    if closing:
        lines[0] += f" ({time_left(closing)})"
    return lines


def _notes(tender_id: int) -> list[str]:
    """What a person should know or check, as in the e-mail."""
    notes = [method_note(tender_id), *triage_notes(tender_id), by_hand_text(tender_id)]
    lines = [f"Note: {one_line(note)}" for note in notes if note]
    if facts := email_section(tender_id).as_text():
        lines += ["", facts]
    return lines


def _is_address(url: str) -> bool:
    return url.isascii() and " " not in url and bool(urlsplit(url).hostname)
