"""How the alert of each verdict is marked, and what goes with it (§11.4)."""

from __future__ import annotations

from dataclasses import dataclass

from django.conf import settings

from tenderscout.eligibility.verdict import Verdict

_SENTENCES = {
    # Only ELIGIBLE may promise this (§11.4).
    Verdict.ELIGIBLE: "You can apply because you meet all the requirements.",
    Verdict.ELIGIBLE_WITH_GAPS: "You can apply once these gaps are closed.",
    Verdict.NEEDS_REVIEW: "A person has to check what is unclear before you decide.",
    Verdict.NOT_ELIGIBLE: "You cannot apply, for these reasons.",
}


@dataclass(frozen=True)
class Notice:
    label: str  # "ELIGIBLE WITH GAPS"
    sentence: str
    draft: bool  # whether a draft bid pack is attached
    whatsapp: bool  # whether it also goes to WhatsApp, when that is enabled


def notice_for(verdict: str) -> Notice:
    """Every verdict gets an e-mail and a Telegram topic; this says what differs."""
    given = Verdict(verdict)
    drafts = settings.TENDERSCOUT_CONFIG.settings.drafts
    return Notice(
        label=given.value.replace("_", " "),
        sentence=_SENTENCES[given],
        draft=given is not Verdict.NOT_ELIGIBLE or drafts.draft_for_not_eligible,
        whatsapp=given in (Verdict.ELIGIBLE, Verdict.ELIGIBLE_WITH_GAPS),
    )
