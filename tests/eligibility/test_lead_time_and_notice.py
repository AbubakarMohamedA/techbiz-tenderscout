"""How long an item takes to get, as people write it, and how each verdict is alerted (§11.4)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from tenderscout.catalogue.definitions import definitions
from tenderscout.eligibility import notice_for
from tenderscout.eligibility.lead_time import NEVER, days_needed

pytestmark = pytest.mark.fr("FR-029")


@pytest.mark.parametrize(
    ("text", "days"),
    [
        ("Same day", 0),
        ("Same week", 7),
        ("1 day for compliant taxpayers; free", 1),
        ("14 days once the application is complete", 14),
        ("2-3 weeks", 21),
        ("10 working days", 14),
        ("About 2 months", 60),
        ("Cannot be obtained: JV or no bid", NEVER),
        ("Not stated: treat as long and start first. Fee KES 2,000", NEVER),
        ("a certification audit cannot be done inside a tender period", NEVER),
        ("Not stated; renew in January", None),
        ("21 days after the award letter (PPADA)", None),  # a deadline, not a time
        ("-", None),
        (None, None),
    ],
)
def test_a_lead_time_is_read_as_days(text: str | None, days: float | None) -> None:
    assert days_needed(text) == days


def test_the_items_of_the_sample_that_cannot_be_had_in_time() -> None:
    never = {i.key for i in definitions().items if days_needed(i.lead_time) == NEVER}
    assert never == {
        "SIMILAR_PROJECTS_COMPLETED",
        "OEM_PARTNER_TIERS",
        "TURNOVER_AVG_3Y",
        "YEARS_IN_BUSINESS",
        "ICTA_ACCREDITATION",
        "ISO_27001",
        "ISO_9001",
        "LIQUIDITY_RATIO",
    }


@pytest.mark.parametrize(
    ("verdict", "label", "draft", "whatsapp"),
    [
        ("ELIGIBLE", "ELIGIBLE", True, True),
        ("ELIGIBLE_WITH_GAPS", "ELIGIBLE WITH GAPS", True, True),
        ("NEEDS_REVIEW", "NEEDS REVIEW", True, False),
        ("NOT_ELIGIBLE", "NOT ELIGIBLE", False, False),
    ],
)
def test_each_verdict_is_marked_and_gets_a_draft_or_not(
    verdict: str, label: str, draft: bool, whatsapp: bool
) -> None:
    notice = notice_for(verdict)
    assert (notice.label, notice.draft, notice.whatsapp) == (label, draft, whatsapp)
    promised = "you meet all the requirements" in notice.sentence
    assert promised == (verdict == "ELIGIBLE")


def test_a_draft_for_not_eligible_can_be_switched_on(settings: Any) -> None:
    config = settings.TENDERSCOUT_CONFIG
    drafts = config.settings.drafts.model_copy(update={"draft_for_not_eligible": True})
    changed = config.settings.model_copy(update={"drafts": drafts})
    settings.TENDERSCOUT_CONFIG = replace(config, settings=changed)
    assert notice_for("NOT_ELIGIBLE").draft
